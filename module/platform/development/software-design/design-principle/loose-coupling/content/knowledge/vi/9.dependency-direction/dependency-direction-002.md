# Tổ chức đồ thị phụ thuộc theo trách nhiệm và mức ổn định

## Mục tiêu

Một hệ thống phần mềm gồm nhiều lớp, package, module và dịch vụ cộng tác với nhau. Cách các thành phần phụ thuộc vào nhau tạo thành **đồ thị phụ thuộc**. Đồ thị này ảnh hưởng trực tiếp đến việc một thay đổi có thể lan đến đâu, thành phần nào phải biên dịch hoặc phát hành lại, và nhóm phát triển có thể thay một chi tiết triển khai mà không sửa chính sách nghiệp vụ hay không.

Thiết kế liên kết lỏng hướng đến việc giảm tác động dây chuyền khi thay đổi triển khai trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Để đạt được điều đó, cần tổ chức đồ thị phụ thuộc theo hai yếu tố: **trách nhiệm mà thành phần sở hữu** và **mức ổn định của hợp đồng mà thành phần cung cấp**. Mã nghiệp vụ nên dựa vào những khái niệm và hợp đồng có lý do thay đổi phù hợp, còn chi tiết dễ biến động nên nằm ở rìa và phụ thuộc vào các hợp đồng ổn định.

Bài học này giải thích cách đọc đồ thị phụ thuộc, phân biệt hướng phụ thuộc mã nguồn với luồng gọi lúc chạy, xác định ranh giới theo trách nhiệm, đánh giá mức ổn định và phát hiện các chu trình gây khó bảo trì.

Sau bài học, bạn có thể:

- Mô tả đồ thị phụ thuộc và phân biệt nó với luồng gọi lúc chạy.
- Nhóm package hoặc module theo trách nhiệm và quyền sở hữu rõ ràng.
- Đánh giá thành phần nào ổn định hơn dựa trên hợp đồng, số lượng bên sử dụng và tần suất thay đổi.
- Định hướng phụ thuộc từ chi tiết dễ thay đổi về abstraction phù hợp.
- Phát hiện chu trình phụ thuộc và lựa chọn cách phá chu trình.
- Kiểm tra kiến trúc bằng sơ đồ, kịch bản thay đổi và kiểm thử ranh giới.

## 1. Đồ thị phụ thuộc thể hiện điều gì?

Đồ thị phụ thuộc biểu diễn các thành phần và quan hệ mà một thành phần cần biết để biên dịch, cấu hình hoặc hoạt động cùng thành phần khác. Có thể biểu diễn bằng đồ thị có hướng:

- Mỗi **đỉnh (node)** đại diện cho một lớp, package, module, thư viện hoặc dịch vụ.
- Mỗi **cạnh (edge)** biểu diễn một quan hệ phụ thuộc có hướng.
- Hướng cạnh cần được định nghĩa nhất quán. Trong bài này, cạnh `A → B` có nghĩa là mã nguồn hoặc hợp đồng của A phụ thuộc vào B.

Ví dụ, nếu `CheckoutService` khai báo trường kiểu `PaymentGateway`, thì package chứa `CheckoutService` có phụ thuộc mã nguồn vào package định nghĩa `PaymentGateway`. Nếu `StripeAdapter` triển khai `PaymentGateway`, adapter cũng phụ thuộc vào abstraction đó.

~~~mermaid
flowchart LR
    C[CheckoutService] --> P[PaymentGateway]
    S[StripeAdapter] --> P
    S --> SDK[Stripe SDK]
~~~

Đồ thị này cho thấy `CheckoutService` biết hợp đồng `PaymentGateway`; `StripeAdapter` biết cả hợp đồng lẫn SDK cụ thể. Thành phần nghiệp vụ không cần phụ thuộc trực tiếp vào SDK.

Cần phân biệt **đồ thị phụ thuộc mã nguồn** với **luồng điều khiển lúc chạy**. Trong ví dụ trên, khi checkout cần thanh toán, `CheckoutService` gọi phương thức trên `PaymentGateway`; đối tượng thực tế được tiêm vào có thể là `StripeAdapter`. Luồng thực thi đi từ checkout đến adapter, nhưng hướng phụ thuộc mã nguồn vẫn có thể hướng từ adapter đến abstraction mà nó triển khai. Hai sơ đồ mô tả hai khía cạnh khác nhau.

Không nên dùng một sơ đồ duy nhất để trả lời mọi câu hỏi kiến trúc. Khi kiểm tra thay đổi cần xem phụ thuộc mã nguồn, khi kiểm tra thời gian phản hồi cần xem luồng gọi lúc chạy, còn khi kiểm tra phát hành cần xem quan hệ triển khai và phiên bản.

## 2. Bắt đầu tổ chức đồ thị từ trách nhiệm

Một thành phần nên có trách nhiệm đủ rõ để người phát triển biết dữ liệu, quy tắc và hành vi nào thuộc quyền sở hữu của nó. Ranh giới có ý nghĩa thường tập hợp những phần tử:

- Cùng phục vụ một khả năng hoặc chính sách nghiệp vụ.
- Cùng bảo vệ một nhóm bất biến.
- Có cùng nguồn quyết định thay đổi hoặc quyền sở hữu.
- Cần được xem xét và kiểm thử cùng nhau khi chính sách đó thay đổi.

Ví dụ trong hệ thống bán hàng, các trách nhiệm có thể gồm:

- Đơn hàng quản lý trạng thái và quy tắc chuyển trạng thái của đơn.
- Thanh toán quản lý ủy quyền, thu tiền và hoàn tiền.
- Kho quản lý tồn kho và giữ hàng.
- Thông báo quản lý cách chuyển nội dung đến email hoặc SMS.

Các trách nhiệm này cộng tác trong một use case đặt hàng, nhưng không nhất thiết thuộc cùng một module. Nếu gộp tất cả vào `OrderManager`, thay đổi về mẫu email hoặc nhà cung cấp thanh toán có thể buộc phải sửa và phát hành lại phần sở hữu quy tắc đơn hàng.

Một sơ đồ trách nhiệm ở mức khái niệm:

~~~mermaid
flowchart TD
    UC[Use case đặt hàng]
    O[Đơn hàng]
    P[Thanh toán]
    I[Kho]
    N[Thông báo]
    UC --> O
    UC --> P
    UC --> I
    UC --> N
~~~

Use case điều phối quá trình cộng tác. Mỗi thành phần vẫn sở hữu chính sách và trạng thái thuộc về nó. Việc một use case gọi nhiều thành phần không có nghĩa các thành phần đó cần bị gom thành một module.

### 2.1. Không nhóm chỉ theo tầng kỹ thuật

Chia dự án thành các package `controllers`, `services`, `repositories` có thể giúp tổ chức mã theo vai trò kỹ thuật, nhưng chưa chắc tạo ra ranh giới trách nhiệm tốt. Một package `services` có thể chứa nhiều chính sách không liên quan; một package `models` có thể gom các kiểu dữ liệu thuộc những miền khác nhau.

Khi hệ thống lớn lên, nên xem xét tổ chức theo khả năng hoặc miền nghiệp vụ, rồi dùng các tầng bên trong mỗi ranh giới khi chúng giúp làm rõ kiến trúc. Ví dụ:

~~~text
orders/
  domain/
  application/
  ports/
  adapters/

payments/
  domain/
  application/
  ports/
  adapters/

inventory/
  domain/
  application/
  ports/
  adapters/
~~~

Cấu trúc này giúp xác định nơi sở hữu quy tắc đơn hàng, thanh toán và kho. Nó cũng giúp giới hạn việc một module truy cập trực tiếp vào nội bộ của module khác.

Tên thư mục chỉ là một gợi ý. Ranh giới thực sự cần được bảo vệ bằng quyền truy cập, API công khai, quy tắc phụ thuộc và kiểm thử kiến trúc. Nếu mọi package vẫn có thể import mọi package khác, cấu trúc thư mục tự nó chưa tạo ra sự tách biệt.

## 3. Đánh giá mức ổn định của thành phần

Một thành phần ổn định là thành phần có hợp đồng ít thay đổi so với những thành phần phụ thuộc vào nó. Ổn định không đồng nghĩa với cũ, lớn, ít được phát triển hoặc không bao giờ thay đổi. Một API mới nhưng được thiết kế quanh khái niệm nghiệp vụ rõ ràng có thể ổn định hơn một thư viện lâu đời nhưng thay đổi liên tục.

Khi đánh giá mức ổn định, hãy xem:

- **Tần suất thay đổi:** hợp đồng hoặc trách nhiệm có thường xuyên thay đổi không?
- **Số lượng bên sử dụng:** có bao nhiêu module, nhóm hoặc hệ thống phải phối hợp khi thay đổi?
- **Mức kiểm soát:** chủ sở hữu có thể thay đổi cả bên cung cấp và bên sử dụng cùng lúc không?
- **Tính phổ quát:** hợp đồng diễn đạt khái niệm ổn định hay phơi bày chi tiết của một nhà cung cấp?
- **Chi phí tương thích:** có thể mở rộng hợp đồng mà vẫn hỗ trợ bên sử dụng cũ không?
- **Nguồn biến động:** thay đổi đến từ chính sách nghiệp vụ, nền tảng kỹ thuật hay tổ chức bên ngoài?

Một thư viện SDK của nhà cung cấp thường biến động theo phiên bản và quyết định bên ngoài. Một hợp đồng `PaymentGateway` được thiết kế theo nhu cầu nghiệp vụ có thể ổn định hơn vì nó không mang các kiểu và mã lỗi riêng của SDK.

Mức ổn định cũng có thể khác nhau giữa các phần trong cùng một module. Một module thanh toán có thể có hợp đồng nghiệp vụ ổn định, trong khi adapter kết nối một nhà cung cấp cụ thể thay đổi thường xuyên. Vì vậy, cần đánh giá đúng thành phần và đúng hợp đồng, không gán nhãn ổn định cho toàn bộ hệ thống chỉ dựa trên tên module.

## 4. Hướng phụ thuộc về phía hợp đồng ổn định

Nguyên tắc Stable Dependencies Principle thường được diễn đạt là thành phần nên phụ thuộc vào những thành phần ổn định hơn chính nó. Nếu một module có nhiều bên sử dụng và ít có thể thay đổi mà không phối hợp, module khác không nên phụ thuộc sâu vào những chi tiết biến động của nó.

Nguyên tắc này giúp hạn chế việc thay đổi ở một chi tiết dễ biến động lan rộng qua đồ thị. Tuy nhiên, chỉ chọn một package có vẻ ổn định rồi phụ thuộc vào nó là chưa đủ. Hợp đồng cần ổn định về ý nghĩa và không để lộ cấu trúc triển khai.

Ví dụ, `CheckoutService` cần thực hiện thanh toán. Một thiết kế phụ thuộc trực tiếp vào SDK:

~~~java
final class CheckoutService {
    private final StripeClient stripe;

    CheckoutService(StripeClient stripe) {
        this.stripe = stripe;
    }

    Receipt checkout(Order order) {
        StripeCharge charge = stripe.createCharge(
            order.total().minorUnits(),
            order.paymentToken()
        );

        return Receipt.from(order, charge.id());
    }
}
~~~

Mã nghiệp vụ phụ thuộc vào `StripeClient`, `StripeCharge` và cách biểu diễn tiền của SDK. Khi đổi nhà cung cấp, mã nghiệp vụ phải hiểu API mới.

Có thể đưa một abstraction phản ánh nhu cầu của nghiệp vụ vào ranh giới:

~~~java
public interface PaymentGateway {
    PaymentResult charge(Money amount, PaymentMethod method);
}
~~~

Dịch vụ checkout phụ thuộc vào hợp đồng đó:

~~~java
final class CheckoutService {
    private final PaymentGateway payments;

    CheckoutService(PaymentGateway payments) {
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

Adapter chuyển hợp đồng nghiệp vụ thành lời gọi SDK cụ thể:

~~~java
final class StripePaymentAdapter implements PaymentGateway {
    private final StripeClient client;

    StripePaymentAdapter(StripeClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        StripeCharge charge = client.createCharge(
            amount.minorUnits(),
            method.providerToken()
        );

        return mapToPaymentResult(charge);
    }
}
~~~

Đồ thị phụ thuộc mã nguồn trở thành:

~~~mermaid
flowchart LR
    C[CheckoutService] --> P[PaymentGateway]
    A[StripePaymentAdapter] --> P
    A --> SDK[Stripe SDK]
~~~

`CheckoutService` vẫn phụ thuộc vào khả năng thanh toán. Sự phụ thuộc đó là cần thiết cho nghiệp vụ. Điều đã thay đổi là nó phụ thuộc vào hợp đồng do ứng dụng định nghĩa, thay vì phụ thuộc vào chi tiết của nhà cung cấp. Adapter cô lập phần dễ biến động.

## 5. Áp dụng Dependency Inversion để đảo hướng phụ thuộc

Dependency Inversion Principle (DIP) hướng dẫn cách tổ chức quan hệ giữa chính sách cấp cao và chi tiết cấp thấp:

- Chính sách cấp cao không nên bị chi phối bởi chi tiết triển khai cấp thấp.
- Cả chính sách và chi tiết nên dựa vào abstraction phù hợp.
- Abstraction thể hiện nhu cầu của bên sử dụng, không chỉ sao chép API của bên cung cấp.

Trong ví dụ thanh toán, `CheckoutService` chứa chính sách điều phối nghiệp vụ; SDK là chi tiết kỹ thuật. `PaymentGateway` là hợp đồng mà ứng dụng cần. Adapter phụ thuộc vào hợp đồng và SDK, rồi chuyển đổi giữa hai thế giới.

**Dependency injection (DI)** cung cấp triển khai cụ thể cho hợp đồng tại điểm khởi tạo ứng dụng. Ví dụ:

~~~java
PaymentGateway gateway =
    new StripePaymentAdapter(stripeClient);

CheckoutService checkout =
    new CheckoutService(gateway);
~~~

Điểm khởi tạo này thường được gọi là composition root. Nó có trách nhiệm kết nối các thành phần và quyết định triển khai nào được sử dụng trong môi trường cụ thể.

DIP và DI liên quan nhưng không đồng nghĩa. DIP là nguyên tắc định hướng quan hệ phụ thuộc; DI là kỹ thuật cung cấp phụ thuộc. Tiêm trực tiếp `StripeClient` vào `CheckoutService` vẫn tạo ra phụ thuộc chặt dù constructor đã nhận đối tượng từ bên ngoài. Hợp đồng cần được thiết kế đúng trước khi DI có thể giúp thay thế triển khai.

## 6. Tổ chức đồ thị theo quy tắc hướng vào trong

Trong kiến trúc phân lớp hoặc kiến trúc hướng miền, một cách tổ chức phổ biến là để các chính sách cốt lõi nằm ở phía trong và chi tiết kỹ thuật nằm ở phía ngoài.

Ví dụ với một module đơn hàng:

- **Domain:** thực thể, value object và quy tắc nghiệp vụ cốt lõi.
- **Application:** use case điều phối nghiệp vụ và định nghĩa các port cần thiết.
- **Infrastructure/adapters:** cơ sở dữ liệu, message broker, API bên ngoài và triển khai các port.
- **Composition root:** cấu hình và kết nối triển khai cụ thể.

Đồ thị phụ thuộc mã nguồn có thể hướng như sau:

~~~mermaid
flowchart TD
    INF[Infrastructure / adapters] --> APP[Application / use cases]
    INF --> DOM[Domain]
    APP --> DOM
    BOOT[Composition root] --> INF
    BOOT --> APP
~~~

Trong mô hình này, Domain không import Application hoặc Infrastructure. Application có thể dùng Domain và định nghĩa các hợp đồng mà use case cần. Infrastructure phụ thuộc vào các hợp đồng đó để triển khai kết nối bên ngoài.

Luồng gọi lúc chạy có thể đi từ Application đến port, rồi đến adapter. Đó không phải lý do để đảo ngược phụ thuộc mã nguồn. Interface được đặt ở phía sở hữu nhu cầu; adapter ở phía ngoài triển khai interface.

Không phải dự án nào cũng cần đúng bốn tầng hoặc cấu trúc package như ví dụ. Điều quan trọng là giữ chính sách nghiệp vụ khỏi phụ thuộc vào framework, cơ sở dữ liệu, giao thức và nhà cung cấp cụ thể.

## 7. Tránh chu trình trong đồ thị phụ thuộc

Một đồ thị có chu trình khi A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A. Chu trình khiến các thành phần khó hiểu và khó thay đổi độc lập:

~~~mermaid
flowchart LR
    A[Orders] --> B[Payments]
    B --> C[Customers]
    C --> A
~~~

Nếu `Orders` cần kiểu `PaymentStatus`, `Payments` cần gọi `CustomerRepository` của `Customers`, còn `Customers` import `Order` để tính điều kiện khách hàng, ba module bị khóa vào nhau. Một thay đổi có thể yêu cầu sửa và kiểm thử cả nhóm.

Các hệ quả thường gặp:

- Khó biên dịch, đóng gói hoặc phát hành module riêng.
- Khó xác định thành phần nào sở hữu quy tắc và kiểu dữ liệu.
- Unit test phải khởi tạo nhiều module hoặc mock sâu.
- Thay đổi nhỏ tạo ra ảnh hưởng dây chuyền khó dự đoán.
- Việc tái sử dụng một module kéo theo toàn bộ nhóm phụ thuộc.

Một số cách phá chu trình:

1. **Đưa hợp đồng về phía bên sử dụng:** module cần khả năng định nghĩa port phù hợp, module cung cấp triển khai port.
2. **Tách kiểu dùng chung có ý nghĩa:** nếu hai bên thực sự chia sẻ một khái niệm ổn định, đưa kiểu đó vào module hợp đồng nhỏ, có chủ sở hữu rõ ràng.
3. **Dùng sự kiện hoặc thông điệp:** khi quan hệ phù hợp với thông báo thay đổi hoặc xử lý bất đồng bộ, bên phát không cần gọi trực tiếp bên nhận.
4. **Gộp các thành phần vốn không có ranh giới độc lập:** nếu hai module luôn thay đổi và phát hành cùng nhau, việc tách chúng có thể không mang lại lợi ích.

Không nên giải quyết mọi chu trình bằng cách tạo một package `common` chứa tất cả kiểu dữ liệu được dùng chung. Package chung phình to có thể trở thành trung tâm phụ thuộc mới. Chỉ tách những abstraction có ý nghĩa và có chính sách thay đổi rõ.

## 8. Đo mức phụ thuộc và nhận diện điểm dễ lan truyền thay đổi

Một số chỉ số cấu trúc có thể hỗ trợ phân tích đồ thị:

- **Fan-in:** số thành phần phụ thuộc vào một thành phần. Fan-in cao cho thấy thành phần có nhiều bên sử dụng; thay đổi hợp đồng có thể ảnh hưởng rộng.
- **Fan-out:** số thành phần mà một thành phần phụ thuộc vào. Fan-out cao có thể làm thành phần khó kiểm thử và dễ bị ảnh hưởng khi các phụ thuộc thay đổi.
- **Chu trình:** nhóm thành phần có thể đi đến nhau theo các cạnh phụ thuộc. Các chu trình làm giảm khả năng tách biệt.
- **Độ sâu phụ thuộc:** số lớp hoặc module phải đi qua để truy tìm một hành vi; quá sâu có thể làm luồng trách nhiệm khó theo dõi.

Các chỉ số này là tín hiệu để điều tra, không phải điểm chất lượng tuyệt đối. Một module dùng chung có fan-in cao có thể là hợp đồng ổn định rất tốt. Một use case điều phối có fan-out vừa phải cũng có thể hợp lý. Cần kết hợp chỉ số với kịch bản thay đổi và quyền sở hữu.

Có thể lập bảng đánh giá:

| Thành phần | Trách nhiệm | Phụ thuộc vào | Bên sử dụng | Mức biến động | Câu hỏi cần kiểm tra |
|---|---|---|---|---|---|
| Domain Order | Quy tắc và trạng thái đơn hàng | Kiểu miền ổn định | Application, báo cáo qua hợp đồng | Thấp đến trung bình | Có bị import SDK hoặc ORM không? |
| CheckoutService | Điều phối use case đặt hàng | Domain, PaymentGateway, InventoryPort | API ứng dụng | Trung bình | Có sở hữu quy tắc của kho hoặc thanh toán không? |
| StripePaymentAdapter | Tích hợp nhà cung cấp | PaymentGateway, Stripe SDK | Composition root | Cao hơn | Kiểu Stripe có rò rỉ ra ngoài không? |
| OrderReadProjection | Phục vụ truy vấn đơn hàng | Sự kiện và schema được công bố | Query API | Thay đổi theo nhu cầu đọc | Có phụ thuộc bảng nội bộ của module khác không? |

Mức biến động cần được xác định từ lịch sử và quyền sở hữu thực tế. Không nên gán “thấp” cho Domain chỉ vì nó nằm trong thư mục `domain`; nếu quy tắc nghiệp vụ thay đổi thường xuyên, hợp đồng đó cũng cần được quản lý phiên bản và tương thích.

## 9. Tách chi tiết dễ biến động khỏi chính sách ổn định

Các chi tiết thường có khả năng biến động cao gồm:

- SDK và API của nhà cung cấp bên ngoài.
- Framework web, ORM hoặc thư viện lưu trữ.
- Cơ sở dữ liệu và cách tổ chức schema.
- Cấu hình môi trường và cơ chế xác thực.
- Hạ tầng triển khai, message broker hoặc dịch vụ đám mây.
- Cách gửi email, SMS hoặc thông báo đẩy.

Các chính sách cốt lõi thường mô tả quy tắc nghiệp vụ mà ứng dụng cần bảo vệ. Để giữ chúng ổn định trước thay đổi triển khai:

- Định nghĩa port theo nhu cầu của use case.
- Dùng kiểu dữ liệu miền nghiệp vụ thay vì kiểu riêng của SDK.
- Chuyển đổi dữ liệu và lỗi tại adapter.
- Giữ cấu hình và khởi tạo triển khai tại composition root.
- Không để entity persistence trở thành hợp đồng công khai nếu bên sử dụng không cần biết nó.
- Đặt kiểm thử hợp đồng tại ranh giới giữa abstraction và adapter.

Một abstraction chỉ có giá trị khi nó làm rõ một khả năng hoặc chính sách. Nếu interface chỉ đổi tên các phương thức SDK nhưng vẫn để lộ mọi kiểu dữ liệu của SDK, nó không tạo ra ranh giới ổn định thực sự.

## 10. Quy trình tổ chức lại đồ thị phụ thuộc

Khi một module khó thay đổi hoặc có nhiều chu trình, hãy phân tích theo trình tự:

1. **Xác định thành phần và hợp đồng:** liệt kê các package/module, API công khai và kiểu dữ liệu được chia sẻ.
2. **Ghi rõ trách nhiệm:** mỗi thành phần sở hữu chính sách, trạng thái hoặc khả năng nào?
3. **Vẽ hướng phụ thuộc mã nguồn:** ghi cạnh A → B khi A cần import hoặc biết hợp đồng của B.
4. **Đánh dấu mức biến động:** dựa trên tần suất thay đổi, quyền sở hữu và số bên sử dụng.
5. **Tìm cạnh rủi ro:** chi tiết dễ thay đổi đang được chính sách cốt lõi import hoặc sử dụng trực tiếp ở đâu?
6. **Tìm chu trình:** xác định nhóm module phụ thuộc lẫn nhau và nguyên nhân của từng cạnh.
7. **Định nghĩa lại hợp đồng:** chuyển abstraction về phía sở hữu nhu cầu, hoặc tách hợp đồng ổn định có ý nghĩa.
8. **Đặt adapter ở rìa:** để adapter phụ thuộc vào abstraction và chi tiết kỹ thuật.
9. **Kiểm tra lại đồ thị:** xác nhận hướng phụ thuộc, quyền sở hữu và khả năng phát hành có đúng như mục tiêu.
10. **Bảo vệ bằng kiểm thử:** thêm quy tắc kiến trúc và contract test để ngăn chu trình hoặc phụ thuộc ngược xuất hiện lại.

Không cần tổ chức lại toàn bộ hệ thống cùng lúc. Hãy chọn một luồng thay đổi gây ảnh hưởng rộng, làm rõ ranh giới của nó và đo lại số thành phần phải sửa sau khi thay đổi.

## 11. Kiểm thử và bảo vệ quy tắc phụ thuộc

Kiến trúc cần được kiểm tra liên tục vì một import tiện tay có thể tạo ra phụ thuộc ngược sau khi ranh giới đã được thiết kế.

Một số loại kiểm tra hữu ích:

- **Unit test:** kiểm tra chính sách nghiệp vụ với các port giả lập, không cần khởi tạo SDK hoặc cơ sở dữ liệu thật.
- **Contract test:** xác nhận adapter tuân thủ chữ ký và ngữ nghĩa của port.
- **Integration test:** xác nhận adapter giao tiếp đúng với hệ thống bên ngoài.
- **Architecture test:** kiểm tra package cốt lõi không phụ thuộc vào package hạ tầng, module không import nội bộ của module khác và đồ thị không có chu trình bị cấm.
- **Build boundary:** cấu hình module hoặc package để trình biên dịch từ chối các quan hệ phụ thuộc không được phép.

Ví dụ quy tắc kiến trúc ở dạng mô tả:

~~~text
domain:
  may_depend_on: []
  must_not_depend_on:
    - application
    - infrastructure
    - web-framework

application:
  may_depend_on:
    - domain
  must_not_depend_on:
    - infrastructure
    - vendor-sdk

infrastructure:
  may_depend_on:
    - application-ports
    - domain
    - vendor-sdk
~~~

Đây là quy tắc minh họa; dự án cần ánh xạ chính xác các package và module thực tế. Nếu một port nằm trong application, adapter có thể phụ thuộc vào application để triển khai port. Nếu port thuộc domain, hướng phụ thuộc cần được điều chỉnh theo quyền sở hữu hợp đồng.

Khi kiểm thử kiến trúc, hãy kiểm tra cả hướng import và các ngoại lệ được phép. Không nên tạo danh sách cấm chung chung khiến mã hợp lệ khó triển khai. Mục tiêu là bảo vệ các ranh giới đã chọn và giúp thay đổi có thể được khoanh vùng.

## 12. Những sai lầm thường gặp

**Chỉ sắp xếp package theo tên tầng.** Cấu trúc `controller/service/repository` không tự thể hiện quyền sở hữu nghiệp vụ. Hãy kiểm tra trách nhiệm và chính sách thay đổi của từng module.

**Để chính sách cốt lõi phụ thuộc vào SDK hoặc framework.** Chi tiết kỹ thuật có thể thay đổi theo nhà cung cấp. Hãy đặt abstraction theo nhu cầu của ứng dụng và chuyển đổi tại adapter.

**Nhầm hướng gọi với hướng phụ thuộc.** Luồng chạy có thể đi từ use case đến adapter, trong khi mã nguồn adapter phụ thuộc vào interface do use case sở hữu. Cần vẽ đúng loại đồ thị đang phân tích.

**Tạo package `common` cho mọi thứ.** Một module chung không có trách nhiệm rõ có thể trở thành nơi mọi thành phần phụ thuộc. Chỉ chia sẻ kiểu hoặc hợp đồng thực sự ổn định và có chủ sở hữu.

**Phá chu trình bằng cách chuyển mọi interface vào module trung tâm.** Việc này có thể tạo một module hợp đồng phình to. Đặt abstraction ở nơi có nhu cầu và trách nhiệm phù hợp.

**Coi fan-in cao là xấu.** Thành phần được nhiều nơi sử dụng có thể là nền tảng ổn định. Rủi ro phụ thuộc vào độ biến động của hợp đồng và khả năng tương thích.

**Tách module nhưng vẫn chia sẻ trạng thái nội bộ.** Hai module có thư mục riêng nhưng cùng truy cập bảng, entity hoặc biến toàn cục vẫn bị liên kết chặt. Ranh giới cần kiểm soát cả dữ liệu và hành vi.

**Tạo abstraction không có lợi ích.** Mỗi interface và adapter làm tăng số hợp đồng phải duy trì. Chỉ thêm chúng khi giúp khoanh vùng thay đổi, thể hiện chính sách hoặc hỗ trợ triển khai độc lập.

## Kết luận

Đồ thị phụ thuộc nên phản ánh quyền sở hữu trách nhiệm và hướng về các hợp đồng có độ ổn định phù hợp. Thành phần nghiệp vụ cần dựa vào abstraction diễn đạt nhu cầu của nó; chi tiết dễ biến động triển khai abstraction ở rìa; các module nên có ranh giới rõ và tránh chu trình không cần thiết. Hãy đánh giá đồ thị bằng kịch bản thay đổi, số bên sử dụng, mức biến động và chi phí phối hợp, rồi bảo vệ hướng phụ thuộc bằng kiểm thử kiến trúc và hợp đồng. Cách tổ chức này giúp thay đổi triển khai ít lan rộng hơn trong khi các thành phần vẫn cộng tác qua những hợp đồng rõ ràng.
