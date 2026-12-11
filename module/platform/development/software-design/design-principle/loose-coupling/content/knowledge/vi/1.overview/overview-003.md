# Vì sao một thay đổi nhỏ có thể kéo theo nhiều thay đổi khác

Một thay đổi chỉ nằm trong vài dòng mã đôi khi khiến nhiều thành phần khác phải sửa theo: màn hình không còn hiển thị đúng, kiểm thử thất bại, báo cáo sai hoặc một quy trình tưởng như không liên quan bị gián đoạn. Hiện tượng này thường xuất hiện khi các thành phần biết quá nhiều về cách triển khai của nhau. Một bên thay đổi chi tiết nội bộ, những bên còn lại cũng phải thay đổi vì đang dựa vào chi tiết đó.

Trong thiết kế phần mềm, mối liên hệ ấy được gọi là **coupling (sự liên kết hoặc phụ thuộc giữa các thành phần)**. Mục tiêu của loose coupling là giảm mức độ một thành phần bị ảnh hưởng bởi thay đổi ở thành phần khác, đồng thời vẫn giữ hợp đồng cộng tác đủ rõ để hệ thống hoạt động đúng.

Sau bài học này, bạn có thể:

- Giải thích vì sao một thay đổi cục bộ có thể lan qua nhiều thành phần.
- Nhận diện dấu hiệu phụ thuộc chặt trong mã nguồn và trong cấu trúc dữ liệu.
- Giải thích vai trò của encapsulation, Dependency Inversion và dependency injection.
- Chọn cách kiểm thử ranh giới để phát hiện thay đổi làm hỏng hợp đồng cộng tác.

## 1. Một thay đổi nhỏ có thể lan rộng như thế nào?

Hãy hình dung một hệ thống bán hàng có thành phần xử lý thanh toán. Ban đầu, `CheckoutService` trực tiếp tạo một đối tượng của nhà cung cấp thanh toán, gọi phương thức riêng của nhà cung cấp và đọc trực tiếp cấu trúc phản hồi của họ. Thành phần lập hóa đơn cũng sử dụng chính cấu trúc phản hồi đó để lấy mã giao dịch.

Khi nhà cung cấp đổi tên trường `transactionId` thành `paymentReference`, thay đổi tưởng như chỉ liên quan đến bộ kết nối thanh toán lại có thể buộc nhóm phát triển sửa:

1. Bộ kết nối để đọc trường mới.
2. `CheckoutService` vì đang hiểu cấu trúc phản hồi cũ.
3. Thành phần lập hóa đơn vì cũng đọc trường đó.
4. Các bài kiểm thử đang tạo dữ liệu theo cấu trúc cũ.
5. Có thể cả báo cáo hoặc tác vụ đối soát nếu chúng lưu và sử dụng mã giao dịch theo cách riêng.

Vấn đề không nằm ở việc nhà cung cấp thay đổi. Các nhà cung cấp, thư viện và yêu cầu nghiệp vụ đều có thể thay đổi. Vấn đề nằm ở chỗ nhiều thành phần đã phụ thuộc trực tiếp vào cùng một chi tiết triển khai. Chi tiết đó trở thành một hợp đồng ngầm mà không ai chủ động quản lý.

```mermaid
flowchart TD
    Provider[Nhà cung cấp thanh toán]
    Gateway[Bộ kết nối thanh toán]
    Checkout[CheckoutService]
    Invoice[Thành phần lập hóa đơn]
    Tests[Kiểm thử]
    Provider --> Gateway
    Gateway --> Checkout
    Gateway --> Invoice
    Provider -. cấu trúc phản hồi bị lộ .-> Checkout
    Provider -. cấu trúc phản hồi bị lộ .-> Invoice
    Provider -. dữ liệu mẫu phụ thuộc .-> Tests
```

Sơ đồ minh họa các phụ thuộc vào cấu trúc phản hồi của nhà cung cấp. Khi cấu trúc ấy đổi, mọi nơi đã dựa vào nó đều có nguy cơ phải đổi theo.

## 2. Coupling là gì?

Coupling mô tả mức độ một thành phần cần biết, dựa vào hoặc phối hợp với thành phần khác để hoàn thành công việc. Hai thành phần có coupling cao thường chia sẻ nhiều giả định về cấu trúc dữ liệu, cách gọi, thứ tự thực hiện, trạng thái hoặc chi tiết triển khai.

Không phải mọi phụ thuộc đều xấu. Một `CheckoutService` cần gọi một cổng thanh toán để xử lý đơn hàng; đó là mối quan hệ cần thiết của nghiệp vụ. Điều cần kiểm soát là **mức độ phụ thuộc vào chi tiết dễ thay đổi**. Nếu `CheckoutService` chỉ cần biết hợp đồng “thực hiện thanh toán và trả về kết quả thanh toán”, nó ít bị ảnh hưởng hơn khi nhà cung cấp đổi SDK hoặc định dạng phản hồi.

Có thể xem coupling qua một số khía cạnh:

| Khía cạnh | Dấu hiệu phụ thuộc chặt | Hướng giảm phụ thuộc |
|---|---|---|
| Triển khai | Thành phần tạo và gọi trực tiếp lớp cụ thể của bên khác | Phụ thuộc vào hợp đồng ổn định; cung cấp triển khai từ bên ngoài |
| Dữ liệu | Nhiều thành phần đọc hoặc sửa cấu trúc nội bộ dùng chung | Che giấu biểu diễn dữ liệu; trao đổi kiểu dữ liệu thuộc hợp đồng |
| Điều khiển | Một thành phần phải biết chuỗi bước nội bộ của thành phần khác | Đóng gói quy trình sau một thao tác có ý nghĩa rõ ràng |
| Thời gian | Các thành phần phải được gọi theo đúng thứ tự hoặc cùng thời điểm | Làm rõ vòng đời; dùng hàng đợi hoặc sự kiện khi nghiệp vụ phù hợp |
| Ngữ nghĩa | Bên gọi dựa vào hành vi phụ, tác dụng phụ hoặc quy ước không được công bố | Xác định rõ ý nghĩa, lỗi, trạng thái và điều kiện của hợp đồng |

Số lượng import hoặc số lời gọi hàm có thể là manh mối, nhưng không đủ để kết luận. Hai thành phần có thể gọi nhau thường xuyên mà vẫn ít phụ thuộc nếu giao tiếp qua một hợp đồng nhỏ, ổn định. Ngược lại, chỉ một lời gọi cũng có thể tạo coupling cao nếu bên gọi phải hiểu sâu cấu trúc nội bộ của bên nhận.

## 3. Vì sao thay đổi lan từ thành phần này sang thành phần khác?

### 3.1. Thành phần phụ thuộc trực tiếp vào lớp cụ thể

Khi một thành phần tự tạo đối tượng của thư viện hoặc dịch vụ cụ thể, nó tự quyết định phải dùng triển khai nào. Việc đổi nhà cung cấp, thay thư viện hoặc thay cách khởi tạo có thể buộc thành phần đó thay đổi. Nếu nhiều thành phần tự tạo cùng một loại đối tượng, chi tiết triển khai bị phân tán khắp mã nguồn.

Ví dụ, `CheckoutService` tự tạo `StripeGateway`. Lớp nghiệp vụ vừa xử lý quy tắc thanh toán vừa biết cách chọn và khởi tạo nhà cung cấp. Nếu cần chuyển sang một cổng khác, mã nghiệp vụ có thể phải sửa dù quy tắc thanh toán không đổi.

### 3.2. Chi tiết nội bộ bị lộ qua dữ liệu hoặc API

Một thành phần có thể che giấu lớp triển khai nhưng vẫn để lộ cấu trúc dữ liệu riêng. Chẳng hạn, nó trả về đối tượng SDK của nhà cung cấp thay vì kết quả thanh toán thuộc mô hình của ứng dụng. Các bên gọi sau đó truy cập trực tiếp trường, mã trạng thái hoặc kiểu lỗi riêng của SDK.

Khi dữ liệu nội bộ bị lộ, thay đổi cấu trúc trở thành thay đổi hợp đồng đối với tất cả người sử dụng. Encapsulation không chỉ là đặt trường ở chế độ `private`; nó còn là kiểm soát thông tin nào được phép đi qua ranh giới thành phần.

### 3.3. Nhiều thành phần dùng chung một cấu trúc dữ liệu có thể thay đổi

Một bảng cơ sở dữ liệu hoặc một lớp dữ liệu dùng chung đôi khi được nhiều module xem như mô hình nội bộ của mình. Khi một module đổi tên trường, tách bảng hoặc thay đổi ý nghĩa giá trị, các module còn lại cũng có thể bị ảnh hưởng.

Chia sẻ dữ liệu không tự động là sai. Rủi ro tăng lên khi các thành phần cùng ghi dữ liệu, phụ thuộc vào cách lưu trữ hoặc hiểu cùng một trường theo những ý nghĩa khác nhau. Hãy phân biệt dữ liệu được chia sẻ có chủ đích qua hợp đồng với cấu trúc lưu trữ nội bộ vô tình trở thành giao diện chung.

### 3.4. Phụ thuộc bắc cầu và vòng phụ thuộc

Một thành phần có thể không gọi trực tiếp thành phần đang thay đổi, nhưng lại phụ thuộc vào một thành phần trung gian. Khi thay đổi lan qua nhiều tầng, việc tìm nguyên nhân và xác định phạm vi ảnh hưởng trở nên khó khăn. Vòng phụ thuộc còn làm cho việc tách, kiểm thử hoặc thay thế từng phần trở nên phức tạp vì các thành phần cần nhau để khởi tạo hoặc biên dịch.

### 3.5. Hợp đồng ngầm và tác dụng phụ

Một phương thức có thể được gọi với tên rất rõ nhưng vẫn có hành vi không được công bố: tự ghi cơ sở dữ liệu, gửi email, cập nhật cache hoặc thay đổi trạng thái dùng chung. Bên gọi có thể dựa vào các tác dụng phụ ấy mà không nhận ra. Khi triển khai thay đổi thứ tự hoặc loại bỏ một tác dụng phụ, hành vi ở nơi khác bị ảnh hưởng.

Hợp đồng vì thế cần mô tả cả điều kiện đầu vào, kết quả, lỗi có thể xảy ra và tác dụng phụ quan trọng. Tên phương thức và chữ ký kiểu dữ liệu chỉ là một phần của hợp đồng.

## 4. Tách hợp đồng khỏi triển khai

Một cách giảm coupling là để thành phần nghiệp vụ phụ thuộc vào một hợp đồng mô tả điều nó cần, còn chi tiết kết nối với nhà cung cấp được đặt ở một adapter riêng.

Ví dụ rút gọn bằng Java dưới đây minh họa sự khác biệt.

**Phụ thuộc trực tiếp vào triển khai cụ thể:**

```java
final class CheckoutService {
    private final StripeGateway gateway = new StripeGateway();

    Receipt pay(Order order) {
        StripeCharge charge = gateway.createCharge(order.total());
        return new Receipt(charge.id(), charge.status());
    }
}
```

`CheckoutService` biết tên lớp của nhà cung cấp, cách gọi của SDK và kiểu phản hồi `StripeCharge`. Thay nhà cung cấp có thể làm thay đổi cả lớp nghiệp vụ.

**Phụ thuộc vào hợp đồng của ứng dụng:**

```java
interface PaymentGateway {
    PaymentResult charge(Money amount);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    Receipt pay(Order order) {
        PaymentResult result = gateway.charge(order.total());
        return Receipt.from(result);
    }
}
```

`CheckoutService` chỉ cần biết `PaymentGateway` và `PaymentResult` thuộc hợp đồng của ứng dụng. Một adapter như `StripePaymentAdapter` có thể triển khai `PaymentGateway`, chuyển đổi kiểu dữ liệu của SDK sang `PaymentResult` và xử lý các khác biệt của nhà cung cấp.

```mermaid
flowchart LR
    Checkout[CheckoutService] --> Contract[PaymentGateway]
    Adapter[StripePaymentAdapter] -. triển khai .-> Contract
    Adapter --> SDK[SDK nhà cung cấp]
    SDK --> Provider[Nhà cung cấp thanh toán]
```

Khi nhà cung cấp đổi API, phần cần sửa chủ yếu nằm trong adapter và các kiểm thử của adapter. `CheckoutService` tiếp tục làm việc với hợp đồng mà nó hiểu.

Hợp đồng phải thuộc về nhu cầu của bên sử dụng. Nếu `PaymentGateway` vẫn trả về `StripeCharge`, nhận một cấu hình riêng của Stripe hoặc phơi bày mã lỗi chỉ Stripe mới có, sự phụ thuộc đã quay lại qua giao diện. Tạo interface nhưng để kiểu dữ liệu và ngữ nghĩa của nhà cung cấp lọt qua interface sẽ không tạo ra ranh giới hữu ích.

## 5. Ba kỹ thuật hỗ trợ loose coupling

### 5.1. Encapsulation: bảo vệ quyết định nội bộ

Encapsulation (đóng gói) gom dữ liệu và hành vi liên quan vào một thành phần, đồng thời giới hạn những gì bên ngoài có thể quan sát hoặc thay đổi. Thành phần chỉ công bố những thao tác cần thiết để cộng tác.

Ví dụ, thay vì để các module khác tự đọc và cập nhật nhiều trường của một đối tượng đơn hàng, đối tượng có thể cung cấp thao tác `confirm()` để kiểm tra điều kiện và chuyển trạng thái theo quy tắc của nó. Các module khác không cần biết trạng thái được lưu bằng trường nào hoặc cần cập nhật những thuộc tính nào cùng lúc.

Đóng gói tốt giúp thay đổi biểu diễn nội bộ mà không buộc bên gọi thay đổi. Tuy nhiên, nếu giao diện công khai quá rộng hoặc trả về đối tượng nội bộ có thể bị sửa tùy ý, ranh giới đóng gói chỉ tồn tại trên danh nghĩa.

### 5.2. Dependency Inversion Principle: đảo chiều phụ thuộc

Dependency Inversion Principle (DIP) là nguyên lý trong SOLID. Nguyên lý này khuyến nghị:

- Module cấp cao chứa chính sách nghiệp vụ không nên phụ thuộc trực tiếp vào module cấp thấp chứa chi tiết kỹ thuật. Cả hai nên phụ thuộc vào abstraction (trừu tượng) phù hợp.
- Abstraction không nên phụ thuộc vào chi tiết; chi tiết nên phụ thuộc vào abstraction.

Trong ví dụ thanh toán, `CheckoutService` là phần nghiệp vụ cấp cao. SDK thanh toán là chi tiết kỹ thuật cấp thấp. Hợp đồng `PaymentGateway` thể hiện nhu cầu của nghiệp vụ; adapter của nhà cung cấp triển khai hợp đồng đó.

DIP không có nghĩa là tạo interface cho mọi lớp. Chỉ nên đưa abstraction vào nơi có ranh giới thay đổi thực sự, nơi cần thay thế triển khai hoặc nơi cần kiểm soát phụ thuộc. Một interface không có ý nghĩa nghiệp vụ, được tạo chỉ để nhân đôi tên phương thức, có thể làm thiết kế khó hiểu hơn.

### 5.3. Dependency Injection: cung cấp phụ thuộc từ bên ngoài

Dependency injection (DI) là cách cung cấp một phụ thuộc cho đối tượng thay vì để đối tượng tự tìm hoặc tự tạo phụ thuộc đó. Constructor injection là cách phổ biến: đối tượng nhận các phụ thuộc bắt buộc qua hàm khởi tạo.

Trong ví dụ trên, `CheckoutService` nhận một `PaymentGateway` qua constructor. Ở điểm lắp ghép ứng dụng (composition root), chương trình quyết định dùng `StripePaymentAdapter`, một adapter khác hoặc một bản giả phục vụ kiểm thử.

DI giúp tách trách nhiệm tạo đối tượng khỏi trách nhiệm sử dụng đối tượng. Nhưng DI tự nó không bảo đảm loose coupling. Nếu lớp nhận một đối tượng quá lớn, phụ thuộc vào nhiều chi tiết riêng hoặc gọi một service locator toàn cục để tìm các phụ thuộc khác, coupling vẫn có thể cao. Chất lượng hợp đồng và ranh giới vẫn là yếu tố quyết định.

## 6. Ví dụ thực tế: thay đổi API tính phí vận chuyển

Giả sử ứng dụng cần lấy phí vận chuyển từ một đối tác bên ngoài. Nếu `OrderService`, màn hình thanh toán và báo cáo đều đọc trực tiếp JSON của đối tác, một thay đổi trường dữ liệu có thể lan đến cả ba nơi.

Có thể tổ chức ranh giới như sau:

1. Định nghĩa hợp đồng `ShippingRateProvider` với thao tác lấy báo giá theo địa chỉ và thông tin kiện hàng.
2. Định nghĩa kết quả `ShippingQuote` theo ngôn ngữ nghiệp vụ của ứng dụng, chẳng hạn giá tiền, đơn vị tiền tệ và thời hạn hiệu lực.
3. Đặt `PartnerShippingAdapter` ở lớp tích hợp. Adapter gọi API, xác thực phản hồi và chuyển đổi JSON của đối tác thành `ShippingQuote`.
4. Tiêm `ShippingRateProvider` vào thành phần cần báo giá. Thành phần nghiệp vụ chỉ xử lý `ShippingQuote`.
5. Viết kiểm thử hợp đồng cho adapter để xác minh việc chuyển đổi phản hồi của đối tác.

Khi đối tác đổi tên trường hoặc định dạng ngày, adapter có thể là nơi duy nhất cần sửa. Nếu đối tác đổi ý nghĩa nghiệp vụ, ví dụ cách tính phụ phí, hợp đồng hoặc quy tắc nghiệp vụ có thể cần cập nhật. Loose coupling giảm phạm vi lan truyền của thay đổi; nó không thể loại bỏ nhu cầu thay đổi ở những nơi thực sự phụ thuộc vào hành vi đã đổi.

## 7. Kiểm thử ranh giới để kiểm soát tác động thay đổi

Kiểm thử nên xác minh hợp đồng mà một thành phần cung cấp cho bên khác, thay vì buộc kiểm thử phải biết quá nhiều về cấu trúc nội bộ.

| Loại kiểm thử | Nên xác minh điều gì? | Ví dụ |
|---|---|---|
| Unit test của nghiệp vụ | Quy tắc nghiệp vụ hoạt động đúng với hợp đồng phụ thuộc | Dùng `FakePaymentGateway` để kiểm tra đơn hàng được xác nhận khi thanh toán thành công |
| Contract test | Adapter tuân thủ hợp đồng đã thống nhất | Kiểm tra phản hồi của đối tác được chuyển thành `ShippingQuote` đúng và lỗi được ánh xạ đúng |
| Integration test | Các thành phần thực sự phối hợp được trong môi trường tích hợp | Kiểm tra cấu hình, kết nối và giao dịch với hệ thống thử nghiệm của nhà cung cấp |
| End-to-end test | Luồng nghiệp vụ quan trọng hoạt động xuyên suốt | Tạo đơn hàng và nhận kết quả thanh toán trong môi trường kiểm thử |

Không cần thay mọi phụ thuộc bằng mock. Nếu mock mô phỏng quá sát cách triển khai nội bộ, kiểm thử có thể tiếp tục xanh dù hợp đồng thực tế đã hỏng, hoặc thất bại khi chỉ refactor chi tiết không ảnh hưởng hành vi. Hãy chọn fake hoặc stub đơn giản cho unit test, kiểm tra hợp đồng ở adapter và dành integration test cho những rủi ro chỉ xuất hiện khi các hệ thống kết nối thật.

Một ranh giới tốt giúp kiểm thử tập trung vào điều bên ngoài có thể quan sát: đầu vào, kết quả, lỗi và tác dụng phụ đã cam kết. Bên trong ranh giới có thể được tái cấu trúc mà không cần viết lại toàn bộ kiểm thử của các thành phần sử dụng.

## 8. Dấu hiệu cho thấy coupling đang quá cao

Khi xem xét một module hoặc chuẩn bị sửa một chức năng, hãy chú ý các dấu hiệu sau:

- Một thay đổi nhỏ thường xuyên yêu cầu sửa nhiều module không cùng trách nhiệm.
- Mã nghiệp vụ import trực tiếp SDK, framework hoặc lớp triển khai của nhà cung cấp.
- Nhiều thành phần truy cập trường nội bộ hoặc cùng sửa một cấu trúc dữ liệu.
- Kiểm thử của một module thất bại chỉ vì cách cài đặt nội bộ của module khác thay đổi.
- Các module tạo thành vòng phụ thuộc hoặc phải khởi tạo theo thứ tự khó giải thích.
- Một thao tác có tác dụng phụ quan trọng nhưng hợp đồng không mô tả tác dụng phụ đó.
- Muốn thay một triển khai phải tìm và sửa nhiều điểm khởi tạo đối tượng.

Không nên kết luận chỉ từ một dấu hiệu. Ví dụ, nhiều module cùng sử dụng một kiểu dữ liệu bất biến, ổn định có thể là lựa chọn hợp lý. Hãy lần theo thay đổi thực tế: thành phần nào biết quyết định nào, thông tin nào đi qua ranh giới và bên nào thật sự cần biết thông tin đó?

## 9. Cách giảm coupling theo từng bước

Khi phát hiện thay đổi đang lan quá rộng, có thể cải thiện dần theo trình tự sau:

1. **Theo dấu đường đi của thay đổi.** Ghi lại các thành phần phải sửa và xác định chúng đang phụ thuộc vào hành vi, dữ liệu hay chi tiết triển khai nào.
2. **Tìm ranh giới có ý nghĩa.** Nhóm những trách nhiệm thường thay đổi cùng nhau; tách phần biến động do nhà cung cấp, framework hoặc lưu trữ khỏi quy tắc nghiệp vụ.
3. **Xác định hợp đồng tối thiểu.** Chỉ công bố thao tác, dữ liệu và lỗi mà bên sử dụng cần. Dùng kiểu dữ liệu có ý nghĩa trong miền nghiệp vụ.
4. **Đóng gói chi tiết.** Chuyển việc đọc dữ liệu bên ngoài, khởi tạo SDK và chuyển đổi định dạng vào adapter hoặc thành phần sở hữu quyết định đó.
5. **Đưa phụ thuộc vào từ bên ngoài.** Dùng constructor injection hoặc cơ chế lắp ghép rõ ràng tại composition root.
6. **Bảo vệ ranh giới bằng kiểm thử.** Thêm unit test cho quy tắc nghiệp vụ và contract test cho adapter; bổ sung integration test khi cần xác minh kết nối thực.
7. **Di chuyển từng phần.** Giữ hợp đồng cũ trong giai đoạn chuyển đổi nếu cần, chuyển từng bên sử dụng sang hợp đồng mới rồi mới loại bỏ đường đi cũ.

Sau mỗi bước, xem lại số thành phần phải thay đổi khi triển khai bên ngoài đổi, mức độ rõ ràng của hợp đồng và khả năng kiểm thử độc lập. Mục tiêu là giảm phạm vi tác động và làm rõ trách nhiệm, không phải đạt một con số coupling bằng không.

## 10. Loose coupling không có nghĩa là không phụ thuộc

Một hệ thống phần mềm không thể hoạt động nếu các thành phần hoàn toàn không liên hệ với nhau. Nghiệp vụ thanh toán cần một khả năng thanh toán; đơn hàng cần biết kết quả để chuyển trạng thái. Điều cần thiết là phụ thuộc đúng vào điều mà thành phần thực sự cần.

Thêm nhiều lớp trung gian, interface hoặc event không tự động làm hệ thống tốt hơn. Mỗi ranh giới mới đều có chi phí: thêm kiểu dữ liệu, cấu hình, chuyển đổi, xử lý lỗi và khó khăn khi lần theo luồng chạy. Với một chi tiết ổn định, đơn giản và chỉ có một cách triển khai, phụ thuộc trực tiếp có thể là lựa chọn hợp lý.

Hãy chọn loose coupling khi lợi ích của việc cô lập thay đổi, thay thế triển khai, kiểm thử độc lập hoặc quản lý quyền sở hữu lớn hơn chi phí của abstraction. Giữ hợp đồng nhỏ, có ý nghĩa và ổn định; để chi tiết biến động nằm sau ranh giới đó.

## Ghi nhớ

Một thay đổi nhỏ lan rộng khi nhiều thành phần cùng dựa vào một chi tiết triển khai hoặc một hợp đồng ngầm. Encapsulation giới hạn thông tin bị lộ; Dependency Inversion định hướng phụ thuộc về abstraction phù hợp; dependency injection cho phép cung cấp triển khai từ bên ngoài. Khi kết hợp với hợp đồng rõ ràng và kiểm thử ranh giới, các kỹ thuật này giúp thay đổi được khoanh vùng và hệ thống dễ bảo trì hơn.
