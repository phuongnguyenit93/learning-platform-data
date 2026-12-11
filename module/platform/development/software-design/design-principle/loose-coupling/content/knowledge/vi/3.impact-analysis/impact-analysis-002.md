# Phân biệt phụ thuộc trực tiếp với phụ thuộc bắc cầu

Khi một module thay đổi, câu hỏi quan trọng không chỉ là “module nào đang gọi nó?” mà còn là “những module nào có thể bị ảnh hưởng qua các lớp trung gian?”. Một thành phần có thể phụ thuộc trực tiếp vào một module khác, trong khi đồng thời phụ thuộc bắc cầu vào nhiều thành phần nằm phía sau module đó. Nếu chỉ nhìn vào các lệnh import hoặc lời gọi ngay trong một file, ta dễ bỏ sót đường lan truyền thay đổi.

Trong thiết kế phần mềm liên kết lỏng, phân biệt được hai loại phụ thuộc giúp xác định đúng phạm vi ảnh hưởng, tìm nơi đang để lộ chi tiết triển khai và quyết định ranh giới nào cần được bảo vệ bằng hợp đồng rõ ràng. Mục tiêu không phải xóa mọi phụ thuộc bắc cầu; mục tiêu là biết chúng tồn tại ở đâu, có bị lộ ra ngoài ý muốn hay không và thay đổi có thể lan theo đường nào.

Sau bài học này, bạn có thể:

- Định nghĩa và nhận diện phụ thuộc trực tiếp, phụ thuộc gián tiếp và phụ thuộc bắc cầu.
- Đọc đồ thị phụ thuộc để tìm các đường đi giữa module.
- Phân biệt phụ thuộc trong mã nguồn, phụ thuộc lúc chạy và phụ thuộc do công cụ quản lý gói khai báo.
- Phân tích cách thay đổi ở một thành phần có thể ảnh hưởng đến các thành phần khác qua nhiều bước.
- Dùng encapsulation, abstraction, dependency inversion và kiểm thử ranh giới để giới hạn tác động.

## 1. Bắt đầu từ một chuỗi phụ thuộc đơn giản

Hãy xét một ứng dụng đặt hàng gồm ba thành phần:

- `CheckoutService` điều phối việc hoàn tất đơn hàng.
- `OrderService` lưu và cập nhật đơn hàng.
- `DatabaseClient` thực hiện thao tác với cơ sở dữ liệu.

Nếu `CheckoutService` gọi `OrderService`, và `OrderService` gọi `DatabaseClient`, ta có chuỗi:

```mermaid
flowchart LR
    Checkout[CheckoutService] --> Order[OrderService]
    Order --> Database[DatabaseClient]
```

Theo quy ước trong bài học, mũi tên `A --> B` có nghĩa là **A phụ thuộc vào B**: A cần B để thực hiện một phần công việc. Vì vậy:

- `CheckoutService` phụ thuộc trực tiếp vào `OrderService`.
- `OrderService` phụ thuộc trực tiếp vào `DatabaseClient`.
- `CheckoutService` phụ thuộc bắc cầu vào `DatabaseClient`, thông qua `OrderService`, nếu hoạt động của `CheckoutService` cần đường xử lý đó.

`CheckoutService` có thể không import `DatabaseClient`, không tạo nó và cũng không gọi trực tiếp phương thức nào của nó. Tuy nhiên, luồng nghiệp vụ mà `CheckoutService` điều phối vẫn dựa vào khả năng lưu trữ do `DatabaseClient` cung cấp ở phía sau.

## 2. Phụ thuộc trực tiếp là gì?

Một thành phần A có **phụ thuộc trực tiếp** vào B khi mã nguồn, cấu hình hoặc hợp đồng của A tham chiếu rõ ràng đến B để thực hiện nhiệm vụ. Tùy kiến trúc và ngôn ngữ, tham chiếu đó có thể xuất hiện dưới dạng:

- Import hoặc khai báo kiểu của B trong chữ ký phương thức.
- Gọi phương thức hoặc đọc thuộc tính của B.
- Tạo hoặc nhận một đối tượng B qua constructor.
- Khai báo B trong cấu hình build, cấu hình runtime hoặc tệp manifest.
- Gửi request đến một API hoặc phát sự kiện mà B trực tiếp sở hữu.

Ví dụ:

```java
final class CheckoutService {
    private final OrderService orders;

    CheckoutService(OrderService orders) {
        this.orders = orders;
    }

    void complete(String orderId) {
        orders.markCompleted(orderId);
    }
}
```

`CheckoutService` phụ thuộc trực tiếp vào kiểu `OrderService` và thao tác `markCompleted`. Nếu đổi tên kiểu, thay chữ ký phương thức hoặc thay ý nghĩa của thao tác này, `CheckoutService` có thể cần thay đổi.

Phụ thuộc trực tiếp không nhất thiết là xấu. Một thành phần phải cộng tác với thành phần khác để hoàn thành trách nhiệm. Điều cần xem xét là nó phụ thuộc vào **hợp đồng ổn định hay chi tiết triển khai dễ biến động**, và phạm vi kiến thức mà hợp đồng yêu cầu.

## 3. Phụ thuộc gián tiếp và phụ thuộc bắc cầu là gì?

Nếu A phụ thuộc B và B phụ thuộc C, A có một đường phụ thuộc gián tiếp đến C. C là **phụ thuộc bắc cầu** của A qua B. Nói cách khác, có một chuỗi gồm ít nhất hai cạnh trong đồ thị phụ thuộc dẫn từ A đến C.

```mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
    C --> D[Module D]
```

Trong đồ thị này:

- B là phụ thuộc trực tiếp của A.
- C là phụ thuộc bắc cầu của A qua B.
- D là phụ thuộc bắc cầu của A qua B và C.
- C là phụ thuộc trực tiếp của B, nhưng là phụ thuộc bắc cầu của A.

Một module có thể vừa là phụ thuộc trực tiếp của một thành phần, vừa là phụ thuộc bắc cầu của thành phần khác. Phân loại luôn cần gắn với điểm xuất phát đang xét.

Trong ví dụ đặt hàng, nếu `CheckoutService` chỉ biết `OrderService`, nó không cần biết `DatabaseClient` được dùng bên trong. Đây là một lợi ích của việc đóng gói: chi tiết phía sau có thể thay đổi mà bên điều phối không cần thay đổi, miễn là hợp đồng `OrderService` và hành vi quan sát được vẫn được giữ.

## 4. Đừng nhầm đường phụ thuộc với đường gọi trực tiếp

Một đồ thị phụ thuộc thường mô tả quan hệ cần thiết để thành phần hoạt động, không nhất thiết là sơ đồ mọi lời gọi hàm trong lúc chạy.

Ví dụ, `CheckoutService` gọi `OrderService`, còn `OrderService` gọi `DatabaseClient`. Khi một yêu cầu hoàn tất đơn hàng chạy qua hệ thống, có thể có chuỗi lời gọi tương ứng. Nhưng trong hệ thống bất đồng bộ, sự kiện, hàng đợi hoặc callback, đường phụ thuộc và thứ tự gọi thực tế có thể khác nhau.

Hãy phân biệt ba câu hỏi:

1. **Ai biết ai?** Thành phần nào tham chiếu đến kiểu, API, cấu hình hoặc hợp đồng của thành phần khác?
2. **Ai gọi ai trong một luồng chạy?** Khi một yêu cầu cụ thể được xử lý, những thành phần nào thực sự được gọi hoặc phát sự kiện?
3. **Ai bị ảnh hưởng khi thay đổi?** Thành phần nào có thể phải sửa, kiểm thử lại hoặc triển khai lại do hợp đồng, dữ liệu hoặc hành vi thay đổi?

Ba câu trả lời có liên quan nhưng không hoàn toàn giống nhau. Một module có thể không gọi trực tiếp module khác nhưng vẫn phụ thuộc vào schema sự kiện mà module đó công bố. Ngược lại, một thành phần có thể được gọi qua một interface ổn định mà không phụ thuộc vào lớp triển khai thực tế.

## 5. Phụ thuộc trong mã nguồn và phụ thuộc của trình quản lý gói

Khái niệm trực tiếp và bắc cầu cũng xuất hiện trong hệ thống build và quản lý thư viện.

Giả sử ứng dụng khai báo thư viện `reporting-core`. Thư viện này lại khai báo `chart-engine`, và `chart-engine` cần `image-codec`:

```mermaid
flowchart TD
    App[Ứng dụng] --> Reporting[reporting-core]
    Reporting --> Chart[chart-engine]
    Chart --> Codec[image-codec]
```

Với ứng dụng:

- `reporting-core` là dependency trực tiếp vì ứng dụng khai báo nó.
- `chart-engine` và `image-codec` là dependency bắc cầu được kéo vào qua các thư viện khác.

Trình quản lý gói có thể tải các dependency bắc cầu để giải quyết dependency graph. Cách các dependency đó được đưa vào classpath, phạm vi biên dịch hoặc runtime phụ thuộc vào hệ sinh thái và cấu hình build. Không nên giả định mọi thư viện bắc cầu đều có thể được mã ứng dụng tham chiếu trực tiếp.

Nếu ứng dụng bắt đầu import `image-codec` dù chưa khai báo nó là dependency trực tiếp, mã nguồn đang dựa vào một chi tiết đến từ dependency bắc cầu. Khi `reporting-core` bỏ `chart-engine` hoặc đổi phiên bản khiến `image-codec` không còn được kéo vào, ứng dụng có thể không biên dịch hoặc không chạy được.

Nếu ứng dụng thực sự sử dụng một thư viện như một phần hợp đồng của chính nó, hãy khai báo dependency trực tiếp và quản lý phiên bản/phạm vi phù hợp theo công cụ build. Điều này làm rõ quyền sở hữu và tránh phụ thuộc tình cờ vào cây dependency của thư viện khác.

## 6. Thay đổi lan truyền qua các cạnh như thế nào?

Xét chuỗi `CheckoutService -> OrderService -> DatabaseClient`. Giả sử `DatabaseClient` đổi cách biểu diễn kết quả truy vấn.

**Trường hợp 1: chi tiết được giữ kín.** `OrderService` chuyển đổi kết quả truy vấn sang kiểu dữ liệu của nghiệp vụ. Chữ ký và hành vi công khai của `OrderService` không đổi. `CheckoutService` không cần biết `DatabaseClient` đã thay đổi.

**Trường hợp 2: chi tiết bị rò rỉ.** `OrderService` trả thẳng đối tượng `DatabaseRow` cho `CheckoutService`. Khi `DatabaseClient` đổi tên trường hoặc kiểu dữ liệu, thay đổi có thể lan qua `OrderService` đến `CheckoutService`, vì hợp đồng công khai đã để lộ kiểu của tầng lưu trữ.

```mermaid
flowchart LR
    Checkout[CheckoutService] --> Order[OrderService]
    Order --> DB[DatabaseClient thay đổi]
    Checkout -. kiểu DatabaseRow bị lộ .-> DB
```

Đồ thị phụ thuộc cho biết nơi cần điều tra. Hợp đồng và mức độ đóng gói quyết định thay đổi có thực sự phải lan đến các thành phần phía trên hay không.

Không phải mọi thay đổi của một dependency đều buộc toàn bộ các thành phần phụ thuộc phải sửa. Nếu chỉ thay cách triển khai bên trong và giữ tương thích, bên sử dụng có thể không nhận thấy khác biệt. Ngược lại, một thay đổi nhỏ trong kiểu dữ liệu công khai hoặc ngữ nghĩa API có thể ảnh hưởng nhiều nơi.

## 7. Phân tích tác động bằng đồ thị phụ thuộc

Khi chuẩn bị thay đổi một module, hãy xác định cả hai hướng truy vấn trên đồ thị:

- **Dependency của một module:** những thành phần mà module đó cần để hoạt động. Đây là các cạnh đi ra theo quy ước A phụ thuộc B.
- **Dependent của một module:** những thành phần đang phụ thuộc vào module đó. Đây là các cạnh đi vào module được xét.

Nếu chuẩn bị thay đổi `OrderService`, hãy tìm các thành phần phụ thuộc trực tiếp vào nó, chẳng hạn `CheckoutService`, `RefundService` và `OrderQueryFacade`. Sau đó xem xét các thành phần phụ thuộc bắc cầu qua các thành phần đó, cùng các hợp đồng hoặc dữ liệu được chia sẻ.

Một quy trình phân tích hữu ích:

1. **Xác định điểm thay đổi.** Ghi rõ module, API, kiểu dữ liệu, cấu hình hoặc hành vi sẽ thay đổi.
2. **Tìm phụ thuộc trực tiếp.** Kiểm tra import, khai báo build, constructor, cấu hình, API client, event schema và các lời gọi liên quan.
3. **Lần theo phụ thuộc bắc cầu.** Đi tiếp qua các module trung gian để tìm các thành phần có thể chịu ảnh hưởng gián tiếp.
4. **Xác minh hợp đồng bị tác động.** Xác định thay đổi có chạm đến kiểu công khai, schema, ngữ nghĩa, lỗi, thứ tự xử lý hay tác dụng phụ không.
5. **Đánh giá mức độ tương thích.** Phân biệt thay đổi nội bộ tương thích với thay đổi phá vỡ hợp đồng hoặc hành vi.
6. **Chọn phạm vi kiểm thử.** Chạy kiểm thử thành phần thay đổi, kiểm thử hợp đồng và các luồng tích hợp liên quan đến đường phụ thuộc.
7. **Cập nhật bản đồ phụ thuộc.** Ghi lại dependency mới, dependency được loại bỏ và các giả định hợp đồng quan trọng để lần phân tích sau dễ hơn.

Không phải cứ đi đến mọi node có đường nối là phải sửa hoặc kiểm thử lại toàn bộ. Hãy dùng đồ thị để lập danh sách ứng viên, rồi xác minh bằng hợp đồng, luồng sử dụng và rủi ro thực tế.

## 8. Ví dụ: tách chi tiết thanh toán khỏi nghiệp vụ đặt hàng

Một thiết kế ban đầu có thể khiến `CheckoutService` biết trực tiếp cả SDK của nhà cung cấp thanh toán:

```java
final class CheckoutService {
    private final StripeClient stripe;

    CheckoutService(StripeClient stripe) {
        this.stripe = stripe;
    }

    PaymentReceipt pay(Order order) {
        StripeResponse response = stripe.charge(order.total());
        return new PaymentReceipt(response.id(), response.status());
    }
}
```

Ở đây `CheckoutService` phụ thuộc trực tiếp vào `StripeClient` và `StripeResponse`. Khi nhà cung cấp đổi SDK, các chi tiết ấy có thể buộc lớp nghiệp vụ thay đổi.

Có thể đặt một hợp đồng của ứng dụng ở giữa:

```java
interface PaymentGateway {
    PaymentResult charge(Money amount);
}

final class CheckoutService {
    private final PaymentGateway payments;

    CheckoutService(PaymentGateway payments) {
        this.payments = payments;
    }

    PaymentReceipt pay(Order order) {
        PaymentResult result = payments.charge(order.total());
        return PaymentReceipt.from(result);
    }
}

final class StripePaymentAdapter implements PaymentGateway {
    private final StripeClient stripe;

    StripePaymentAdapter(StripeClient stripe) {
        this.stripe = stripe;
    }

    public PaymentResult charge(Money amount) {
        StripeResponse response = stripe.charge(amount);
        return PaymentResult.from(response.id(), response.status());
    }
}
```

Đồ thị phụ thuộc được tổ chức lại:

```mermaid
flowchart LR
    Checkout[CheckoutService] --> Contract[PaymentGateway]
    Adapter[StripePaymentAdapter] -. triển khai .-> Contract
    Adapter --> SDK[StripeClient / SDK]
```

`CheckoutService` phụ thuộc trực tiếp vào abstraction `PaymentGateway`. `StripePaymentAdapter` phụ thuộc trực tiếp vào SDK và cũng phụ thuộc vào hợp đồng `PaymentGateway` mà nó triển khai. Khi lắp ghép ứng dụng, một adapter cụ thể được cung cấp cho `CheckoutService` để thực hiện hợp đồng đó. Ở mức mã nguồn, SDK vẫn là dependency của adapter; nó không trở thành dependency trực tiếp trong hợp đồng hoặc mã nguồn của `CheckoutService`. Đây chính là ranh giới giúp thay SDK mà không buộc nghiệp vụ đặt hàng phải biết chi tiết nhà cung cấp.

Ví dụ này thể hiện Dependency Inversion: module nghiệp vụ dựa vào abstraction phù hợp với nhu cầu của nó, còn adapter phụ thuộc vào abstraction để kết nối với chi tiết kỹ thuật. Dependency injection cung cấp adapter khi lắp ghép ứng dụng. Hai kỹ thuật hỗ trợ kiểm soát phụ thuộc, nhưng vẫn cần hợp đồng nhỏ và chuyển đổi dữ liệu đúng cách.

## 9. Khi nào phụ thuộc bắc cầu trở thành rủi ro?

Phụ thuộc bắc cầu là điều bình thường trong hệ thống có nhiều lớp. Rủi ro tăng khi một hoặc nhiều điều sau xuất hiện:

- **Rò rỉ chi tiết triển khai:** kiểu dữ liệu hoặc ngoại lệ của một dependency sâu xuất hiện trong API công khai của module phía trên.
- **Phụ thuộc tình cờ:** mã ứng dụng sử dụng thư viện chỉ được kéo vào qua một dependency khác mà không khai báo quyền sử dụng trực tiếp.
- **Chuỗi phụ thuộc dài và khó quan sát:** thay đổi ở một module tạo ra nhiều ảnh hưởng khó lần theo vì không có bản đồ dependency hoặc hợp đồng rõ ràng.
- **Vòng phụ thuộc:** A cần B, B cần C, nhưng C lại cần A. Vòng này làm khó việc tách module, kiểm thử và xác định thứ tự khởi tạo.
- **Hợp đồng không ổn định:** module trung gian chuyển nguyên dữ liệu, lỗi hoặc trạng thái của dependency sâu ra ngoài.
- **Kiểm thử phụ thuộc quá nhiều tầng:** muốn kiểm thử một quy tắc nghiệp vụ phải khởi động nhiều thành phần hạ tầng không liên quan đến quy tắc đó.

Ngược lại, một chuỗi phụ thuộc có thể được kiểm soát tốt nếu mỗi tầng giữ trách nhiệm rõ ràng, chuyển đổi dữ liệu tại ranh giới và công bố hợp đồng ổn định.

## 10. Cách giới hạn tác động của phụ thuộc bắc cầu

### 10.1. Encapsulation và adapter

Đặt chi tiết thư viện, cơ sở dữ liệu hoặc dịch vụ bên ngoài sau một thành phần sở hữu việc tích hợp. Adapter chuyển đổi kiểu dữ liệu và lỗi của bên ngoài sang mô hình mà ứng dụng sử dụng. Thành phần nghiệp vụ không cần biết dependency sâu được khởi tạo hoặc gọi như thế nào.

### 10.2. Dependency Inversion

Để module nghiệp vụ phụ thuộc vào abstraction thể hiện điều nó cần. Abstraction không nên chứa kiểu dữ liệu hoặc ngữ nghĩa riêng của thư viện cấp thấp. Module triển khai chi tiết phụ thuộc vào hợp đồng đó.

### 10.3. Dependency Injection

Cung cấp implementation ở composition root hoặc cơ chế lắp ghép phù hợp. Thành phần sử dụng nhận đúng hợp đồng qua constructor hoặc một điểm cấu hình rõ ràng. Điều này giúp thay adapter trong kiểm thử và giảm việc tự tạo dependency cụ thể ở nhiều nơi.

### 10.4. Quản lý dependency của thư viện có chủ đích

Khai báo trực tiếp những thư viện mà mã nguồn hoặc hợp đồng của module thực sự sử dụng. Khóa hoặc kiểm soát phiên bản theo chính sách dự án, xem xét license và cập nhật bảo mật theo quy trình của dự án. Tránh dựa vào việc một thư viện tình cờ xuất hiện trong cây dependency của thư viện khác.

### 10.5. Kiểm thử theo ranh giới

- Unit test xác minh quy tắc của module với abstraction hoặc fake phù hợp.
- Contract test xác minh adapter tuân thủ hợp đồng và chuyển đổi dữ liệu đúng.
- Integration test xác minh các thành phần và dependency thật phối hợp được.
- End-to-end test xác minh một số luồng nghiệp vụ quan trọng xuyên suốt hệ thống.

Không cần mock mọi tầng. Kiểm thử nên tập trung vào hợp đồng và rủi ro tại từng ranh giới; mock quá sâu có thể khiến kiểm thử gắn với chi tiết triển khai và bỏ sót lỗi tích hợp thực tế.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Phụ thuộc bắc cầu luôn xấu | Nó là kết quả tự nhiên của phân lớp; chỉ trở thành vấn đề khi không được kiểm soát hoặc bị lộ ra ngoài ý muốn |
| Không import một thư viện nghĩa là không phụ thuộc vào nó | Module vẫn có thể phụ thuộc gián tiếp qua API, schema, cấu hình hoặc thành phần trung gian |
| Mọi thay đổi ở dependency sâu đều buộc module phía trên sửa | Nếu hợp đồng phía trên che giấu chi tiết và giữ tương thích, module phía trên có thể không cần thay đổi |
| Thêm interface là tự động loại bỏ dependency | Interface có ích khi nó tạo hợp đồng phù hợp; nếu vẫn để lộ kiểu và ngữ nghĩa của implementation thì phụ thuộc vẫn tồn tại |
| Dependency injection loại bỏ mọi phụ thuộc | DI thay đổi cách cung cấp implementation; thành phần vẫn phụ thuộc vào hợp đồng mà nó sử dụng |
| Mọi node có đường đi đến module thay đổi đều cần sửa | Đồ thị cho biết phạm vi cần xem xét; hợp đồng và luồng sử dụng quyết định nơi thực sự bị ảnh hưởng |

## 12. Bài tập phân tích nhanh

Một ứng dụng có đồ thị sau:

```mermaid
flowchart LR
    Web[WebController] --> Checkout[CheckoutService]
    Checkout --> Payment[PaymentGateway]
    Adapter[BankAdapter] -. triển khai .-> Payment
    Adapter --> SDK[Bank SDK]
    Checkout --> Orders[OrderRepository]
    Orders --> ORM[ORM Library]
```

Hãy tự trả lời các câu hỏi:

1. Những dependency trực tiếp của `CheckoutService` là gì?
2. `Bank SDK` có phải dependency trực tiếp của `WebController` không? Hãy giải thích đường phụ thuộc.
3. Nếu `Bank SDK` đổi kiểu phản hồi, những thành phần nào cần được kiểm tra trước?
4. Nếu `BankAdapter` chuyển đổi hoàn toàn kiểu SDK sang `PaymentResult` và không để lộ kiểu SDK, `CheckoutService` có cần đổi không? Điều kiện nào phải được giữ?
5. Nếu mã nguồn `CheckoutService` bắt đầu import `Bank SDK`, điều gì đã thay đổi trong ranh giới phụ thuộc?

Gợi ý: `CheckoutService` trực tiếp phụ thuộc `PaymentGateway` và `OrderRepository`. Trong đồ thị mã nguồn, `BankAdapter` phụ thuộc vào `Bank SDK` và triển khai `PaymentGateway`; `WebController` không trực tiếp tham chiếu SDK. Khi chạy, `CheckoutService` được cung cấp adapter làm implementation của hợp đồng, nhưng điều đó không khiến mã nguồn của `CheckoutService` phụ thuộc vào kiểu SDK. Khi SDK đổi, kiểm tra adapter, contract test và integration test trước. `CheckoutService` có thể không cần đổi nếu hợp đồng và hành vi quan sát được của `PaymentGateway` vẫn tương thích. Nếu nó import SDK, chi tiết triển khai đã bị kéo qua ranh giới vào module nghiệp vụ.

## Ghi nhớ

Phụ thuộc trực tiếp là quan hệ mà một thành phần tham chiếu rõ ràng đến thành phần khác. Phụ thuộc bắc cầu là quan hệ có được qua một hoặc nhiều thành phần trung gian trong đồ thị phụ thuộc. Phân biệt hai loại giúp lần theo phạm vi ảnh hưởng và phát hiện chi tiết đang rò rỉ qua ranh giới. Hãy đọc đồ thị theo hướng “A phụ thuộc B”, xác minh hợp đồng bị tác động, đóng gói dependency sâu sau adapter hoặc abstraction phù hợp và kiểm thử tại các ranh giới. Một hệ thống có thể có nhiều tầng phụ thuộc mà vẫn dễ bảo trì khi mỗi tầng chỉ công bố điều bên sử dụng thực sự cần.
