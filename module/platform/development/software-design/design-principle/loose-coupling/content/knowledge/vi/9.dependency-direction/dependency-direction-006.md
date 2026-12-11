# Đặt hợp đồng ở phía có nhu cầu và quyền sở hữu phù hợp

Một module nghiệp vụ cần lưu đơn hàng, gửi thanh toán hoặc lấy thông tin vận chuyển. Nếu module đó tham chiếu trực tiếp đến lớp cụ thể của cơ sở dữ liệu, SDK hay nhà cung cấp, hướng phụ thuộc sẽ kéo chính sách nghiệp vụ về phía chi tiết kỹ thuật. Khi chi tiết thay đổi, module nghiệp vụ có thể phải thay đổi theo.

Dependency Inversion Principle (DIP) đề xuất đảo chiều phụ thuộc mã nguồn: module cấp cao và module cấp thấp cùng phụ thuộc vào abstraction phù hợp; abstraction không phụ thuộc vào chi tiết, còn chi tiết triển khai phụ thuộc vào abstraction. Một quyết định quan trọng khi áp dụng nguyên lý này là **đặt hợp đồng ở đâu và ai sở hữu nó**.

Với một khả năng mà module nghiệp vụ cần, hợp đồng thường nên được định nghĩa ở phía có nhu cầu đó. Module sử dụng mô tả điều nó cần bằng ngôn ngữ của nghiệp vụ; adapter ở phía hạ tầng triển khai hợp đồng và chuyển đổi sang API hoặc SDK cụ thể. Cách đặt này giúp bên sử dụng kiểm soát hợp đồng mà nó phụ thuộc, trong khi chi tiết bên ngoài có thể thay đổi độc lập.

Sau bài học này, bạn có thể:

- Giải thích vì sao vị trí sở hữu abstraction ảnh hưởng đến hướng phụ thuộc.
- Đặt port/hợp đồng ở phía module có nhu cầu và đặt adapter ở phía triển khai.
- Phân biệt phụ thuộc mã nguồn với luồng gọi tại runtime và vai trò của composition root.
- Nhận diện hợp đồng bị chi phối bởi chi tiết kỹ thuật hoặc được đặt sai module.
- Phân biệt hợp đồng nội bộ do consumer sở hữu với API công khai do provider công bố.
- Kiểm thử hướng phụ thuộc và khả năng thay thế implementation qua hợp đồng.

## 1. Vì sao vị trí của hợp đồng quan trọng?

Giả sử `CheckoutService` cần thực hiện thanh toán. Một thiết kế ban đầu có thể để lớp nghiệp vụ import và tạo client cụ thể của nhà cung cấp:

```java
package checkout;

import com.vendor.payments.VendorClient;
import com.vendor.payments.VendorCharge;

final class CheckoutService {
    private final VendorClient client = new VendorClient();

    Receipt pay(Order order) {
        VendorCharge charge = client.createCharge(order.total());
        return new Receipt(charge.reference());
    }
}
```

`CheckoutService` vừa thực hiện quy tắc điều phối đơn hàng, vừa biết cách khởi tạo SDK, kiểu phản hồi và API riêng của nhà cung cấp. Nếu thay nhà cung cấp, mã nghiệp vụ có thể phải sửa. Module cấp cao đang phụ thuộc vào một chi tiết cấp thấp.

Ta có thể thêm interface, nhưng vị trí của interface vẫn quan trọng. Nếu interface được đặt trong package của SDK adapter và dùng kiểu `VendorCharge`, sự phụ thuộc vào nhà cung cấp vẫn nằm trong hợp đồng. Chỉ đổi từ class sang interface chưa đủ để đảo chiều phụ thuộc.

```mermaid
flowchart LR
    Checkout[CheckoutService] --> VendorContract[Hợp đồng mang kiểu Vendor]
    VendorContract --> VendorSDK[Vendor SDK]
```

Hợp đồng tốt cần thể hiện nhu cầu của `CheckoutService`, không sao chép cấu trúc của SDK. Khi đó, module nghiệp vụ có thể sở hữu abstraction; adapter phụ thuộc vào abstraction này để kết nối với nhà cung cấp.

## 2. Hợp đồng thuộc về phía có nhu cầu

Trong một ranh giới cộng tác nội bộ, hãy bắt đầu bằng câu hỏi: **module sử dụng cần khả năng nào để thực hiện chính sách của nó?** Module đó định nghĩa hợp đồng diễn đạt khả năng cần thiết.

Ví dụ, checkout cần một khả năng “thu tiền cho đơn hàng” và kết quả nghiệp vụ đủ để tiếp tục quy trình. Hợp đồng có thể là:

```java
package checkout.application;

public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

Các kiểu `PaymentRequest` và `PaymentResult` cũng thuộc ngôn ngữ của ứng dụng. Chúng không nên chứa kiểu riêng của SDK như `VendorCharge`, `VendorErrorCode` hoặc cấu hình HTTP của nhà cung cấp.

`CheckoutService` sử dụng hợp đồng đó:

```java
package checkout.application;

final class CheckoutService {
    private final PaymentGateway payments;

    CheckoutService(PaymentGateway payments) {
        this.payments = payments;
    }

    Receipt pay(Order order) {
        PaymentResult result = payments.charge(
            new PaymentRequest(order.id(), order.total())
        );
        return Receipt.from(result);
    }
}
```

Module checkout quyết định thao tác cần thiết, dữ liệu đầu vào, kết quả và lỗi nghiệp vụ mà nó có thể xử lý. Hợp đồng được thiết kế quanh nhu cầu đó, nên module không cần thay đổi chỉ vì SDK đổi tên phương thức hoặc cấu trúc phản hồi.

## 3. Adapter ở phía chi tiết triển khai

Module hạ tầng cung cấp adapter triển khai hợp đồng của ứng dụng. Adapter chịu trách nhiệm chuyển đổi giữa mô hình của ứng dụng và API cụ thể:

```java
package infrastructure.payment;

import checkout.application.PaymentGateway;
import checkout.application.PaymentRequest;
import checkout.application.PaymentResult;

final class VendorPaymentAdapter implements PaymentGateway {
    private final VendorClient client;

    VendorPaymentAdapter(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        VendorCharge response = client.createCharge(
            request.orderId().value(),
            request.amount().value(),
            request.amount().currency().code()
        );

        return PaymentResult.accepted(response.reference());
    }
}
```

Adapter biết SDK và phụ thuộc vào nó. Adapter cũng biết hợp đồng `PaymentGateway` vì nó phải triển khai hợp đồng đó. Chiều phụ thuộc mã nguồn hướng về abstraction do module ứng dụng sở hữu.

```mermaid
flowchart LR
    subgraph App[Module ứng dụng]
        Checkout[CheckoutService]
        Port[PaymentGateway]
        Checkout --> Port
    end
    subgraph Infra[Module hạ tầng]
        Adapter[VendorPaymentAdapter]
        SDK[Vendor SDK]
        Adapter -. triển khai .-> Port
        Adapter --> SDK
    end
```

Khi thay nhà cung cấp, có thể viết `AnotherVendorPaymentAdapter` cũng triển khai `PaymentGateway`. `CheckoutService` tiếp tục phụ thuộc vào cùng hợp đồng. Adapter mới chịu trách nhiệm chuyển đổi khác biệt của nhà cung cấp.

## 4. Phụ thuộc mã nguồn khác với luồng gọi lúc chạy

Sơ đồ kiến trúc cần phân biệt hai hướng:

- **Hướng phụ thuộc mã nguồn:** module nào import, tham chiếu hoặc triển khai kiểu của module nào.
- **Luồng điều khiển lúc chạy:** lời gọi thực tế đi đến implementation nào sau khi ứng dụng được lắp ghép.

Trong ví dụ trên, mã nguồn `CheckoutService` phụ thuộc vào `PaymentGateway`. `VendorPaymentAdapter` cũng phụ thuộc vào `PaymentGateway` vì nó triển khai interface. Khi chạy, `CheckoutService` gọi `payments.charge(...)`; đối tượng được tiêm là `VendorPaymentAdapter`, nên lời gọi được thực thi trong adapter rồi chuyển đến SDK.

```mermaid
sequenceDiagram
    participant C as CheckoutService
    participant A as VendorPaymentAdapter
    participant S as Vendor SDK
    C->>A: charge(request) qua PaymentGateway đã inject
    A->>S: createCharge(...)
    S-->>A: VendorCharge
    A-->>C: PaymentResult
```

Luồng gọi lúc chạy có thể đi từ module ứng dụng ra hạ tầng, trong khi hướng phụ thuộc mã nguồn vẫn hướng về abstraction của ứng dụng. Đây là ý nghĩa quan trọng của Dependency Inversion; không phải yêu cầu mọi lời gọi runtime đều đi từ chi tiết về nghiệp vụ.

## 5. Composition root kết nối hợp đồng với implementation

Nếu module nghiệp vụ chỉ biết interface, cần có một nơi chọn implementation cụ thể. Nơi đó thường được gọi là **composition root**: điểm lắp ghép các thành phần của ứng dụng, chẳng hạn cấu hình khởi động hoặc container dependency injection.

```java
final class ApplicationBootstrap {
    Application start() {
        VendorClient vendorClient = new VendorClient(loadVendorConfig());
        PaymentGateway payments = new VendorPaymentAdapter(vendorClient);

        CheckoutService checkout = new CheckoutService(payments);
        return new Application(checkout);
    }
}
```

Composition root biết cả abstraction lẫn implementation để kết nối chúng. Đây là nơi phù hợp để quyết định dùng adapter sản xuất, adapter sandbox hoặc fake phục vụ kiểm thử. Module nghiệp vụ không tự tạo adapter và không cần tìm implementation qua một service locator toàn cục.

Với framework DI, cấu hình có thể khai báo binding giữa `PaymentGateway` và `VendorPaymentAdapter`. Dù dùng framework hay khởi tạo thủ công, nguyên tắc vẫn giống nhau: việc chọn implementation nằm ở điểm lắp ghép, còn module sử dụng chỉ nhận hợp đồng mà nó cần.

## 6. Hợp đồng cần được viết bằng ngôn ngữ của bên sở hữu

Một interface được đặt đúng package nhưng vẫn có thể sai về ngữ nghĩa nếu nó phản chiếu chi tiết triển khai. Hãy kiểm tra tên và kiểu dữ liệu của hợp đồng:

| Hợp đồng bị chi phối bởi chi tiết | Hợp đồng thể hiện nhu cầu |
|---|---|
| `VendorClientWrapper` | `PaymentGateway` |
| `createVendorCharge(VendorChargeRequest)` | `charge(PaymentRequest)` |
| Trả về `VendorCharge` | Trả về `PaymentResult` |
| Ném `VendorTransportException` trực tiếp | Ánh xạ sang lỗi ứng dụng có thể xử lý |
| Nhận `VendorConfig` | Nhận dữ liệu nghiệp vụ cần cho thao tác |

Hợp đồng nên công bố:

- Mục đích của thao tác và điều kiện đầu vào.
- Ý nghĩa kết quả, bao gồm trạng thái thành công hoặc từ chối.
- Các lỗi nghiệp vụ mà caller có thể xử lý.
- Tác dụng phụ và cam kết về tính nhất quán nếu có.
- Những điều caller có thể dựa vào mà không cần biết implementation.

Ví dụ, `PaymentResult.accepted(reference)` diễn đạt kết quả theo ngôn ngữ của ứng dụng. Adapter có thể ánh xạ một hoặc nhiều trạng thái SDK sang kết quả này. Nếu provider mới có trạng thái khác, adapter xử lý việc chuyển đổi và kiểm thử cần xác minh ngữ nghĩa vẫn phù hợp.

## 7. Tránh tạo abstraction chỉ để đảo chiều trên giấy

Không phải mọi lớp đều cần một interface. Tạo interface cho mỗi class có thể làm tăng số kiểu và cấu hình mà không tạo ra ranh giới hữu ích.

Hợp đồng riêng có giá trị khi:

- Module nghiệp vụ cần tách khỏi một chi tiết có khả năng thay đổi.
- Có nhiều implementation hợp lệ, ví dụ production, sandbox và fake.
- Ranh giới cần kiểm thử độc lập hoặc có quyền sở hữu khác nhau.
- Hợp đồng mô tả một khả năng nghiệp vụ có ý nghĩa.

Hợp đồng có thể không cần thiết khi:

- Lớp là chi tiết nội bộ nhỏ, ổn định và chỉ được dùng trong cùng một module.
- Interface chỉ lặp lại đúng một implementation mà không bảo vệ ranh giới nào.
- Hợp đồng chung chung như `IManager`, `IProcessor` không thể hiện nhu cầu cụ thể.
- Interface buộc phải tạo nhiều kiểu dữ liệu và chuyển đổi không đem lại lợi ích rõ ràng.

Mục tiêu không phải tăng số lượng abstraction mà là đặt các abstraction cần thiết tại đúng nơi sở hữu quyết định và nhu cầu.

## 8. Interface Segregation và hợp đồng theo nhu cầu cụ thể

Khi một module tiêu thụ một interface quá rộng, nó phụ thuộc vào nhiều thao tác mà nó không cần. Interface Segregation Principle (ISP) khuyến nghị chia hợp đồng theo nhóm nhu cầu của client, để mỗi client chỉ phụ thuộc vào những thao tác liên quan.

Ví dụ, interface hạ tầng tổng quát:

```java
interface PaymentPlatform {
    PaymentResult charge(PaymentRequest request);
    void refund(RefundRequest request);
    SettlementReport settle(SettlementPeriod period);
    void configureWebhook(WebhookConfig config);
}
```

`CheckoutService` chỉ cần `charge`, nhưng phải phụ thuộc vào kiểu hoàn tiền, đối soát và webhook. Có thể tách các hợp đồng theo nhu cầu:

```java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

interface RefundProcessor {
    RefundResult refund(RefundRequest request);
}

interface SettlementReader {
    SettlementReport read(SettlementPeriod period);
}
```

Các hợp đồng có thể được triển khai bởi cùng một adapter vật lý nếu phù hợp, nhưng mỗi module chỉ phụ thuộc vào khả năng mà nó sử dụng. Việc chia hợp đồng phải phản ánh nhóm nhu cầu có ý nghĩa, không tách từng phương thức một cách máy móc.

## 9. Khi nào hợp đồng nên thuộc về provider?

Quy tắc đặt hợp đồng ở phía có nhu cầu chủ yếu áp dụng cho abstraction nội bộ mà một module sử dụng để gọi một khả năng bên ngoài. Tuy nhiên, không phải mọi hợp đồng trong mọi bối cảnh đều do consumer định nghĩa.

Với một API công khai hoặc dịch vụ phân tán, provider thường chịu trách nhiệm công bố và quản lý hợp đồng dịch vụ: endpoint, schema request/response, ý nghĩa trạng thái, xác thực, giới hạn và chính sách tương thích. Provider là bên sở hữu khả năng và phải bảo đảm API đã công bố được vận hành theo cam kết.

Consumer không thể tự thay đổi hợp đồng công khai của provider. Nhưng consumer có thể định nghĩa một **port nội bộ** theo nhu cầu của chính nó và dùng adapter để chuyển đổi giữa port đó với API bên ngoài.

```mermaid
flowchart LR
    subgraph Consumer[Ứng dụng consumer]
        UseCase[Use case]
        Port[Port nội bộ do consumer sở hữu]
        Adapter[Consumer adapter]
        UseCase --> Port
        Adapter -. triển khai .-> Port
    end
    API[API công khai do provider quản lý]
    Adapter --> API
    Provider[Provider service] --> API
```

Ví dụ, nhà cung cấp vận chuyển công bố REST API với schema riêng. Ứng dụng của bạn không nên yêu cầu nhà cung cấp đổi schema chỉ để phù hợp với `ShippingQuote` nội bộ. Thay vào đó, `ShippingRateProvider` có thể là port của ứng dụng; `PartnerShippingAdapter` gọi REST API và chuyển response sang `ShippingQuote`.

Phân biệt hai quyền sở hữu:

- **Provider sở hữu hợp đồng dịch vụ công khai** và chịu trách nhiệm về tính tương thích với consumer.
- **Consumer sở hữu abstraction nội bộ** diễn đạt điều use case của nó cần, đồng thời quyết định cách cô lập API bên ngoài.

Trong một hệ thống sự kiện, publisher thường quản lý schema và ngữ nghĩa của sự kiện công khai mà nó phát ra. Consumer có thể kiểm thử các giả định của mình bằng consumer-driven contract test và dùng adapter để chuyển payload sang mô hình nội bộ. Việc kiểm thử theo nhu cầu consumer bổ sung bằng chứng tương thích; nó không tự chuyển quyền sở hữu API công khai từ publisher sang consumer.

## 10. Kiểm thử hướng phụ thuộc và hợp đồng

Kiểm thử cần xác minh cả hướng phụ thuộc trong mã nguồn lẫn hành vi của implementation tại ranh giới.

| Loại kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Unit test của use case | Nghiệp vụ chỉ cần port và xử lý kết quả/lỗi đúng | Dùng `FakePaymentGateway` kiểm tra checkout khi thanh toán thành công hoặc bị từ chối |
| Contract test của adapter | Adapter chuyển đổi API/SDK sang hợp đồng ứng dụng đúng | `VendorCharge` được ánh xạ thành `PaymentResult` và lỗi được ánh xạ phù hợp |
| Integration test | Adapter phối hợp đúng với hệ thống bên ngoài hoặc sandbox | Request gửi tới nhà cung cấp có dữ liệu và cấu hình đúng |
| Architecture test | Module nghiệp vụ không phụ thuộc package hạ tầng | Kiểm tra package `checkout.application` không import `infrastructure.payment` |
| Consumer/provider contract test | API công khai đáp ứng schema và kỳ vọng đã thống nhất | Provider xác minh response tương thích với consumer đã đăng ký |

Một fake nên thực hiện ngữ nghĩa của port, không mô phỏng chi tiết SDK. Nếu unit test của `CheckoutService` phải tạo `VendorCharge` hoặc mock `VendorClient`, abstraction chưa che giấu được chi tiết bên ngoài.

Architecture test có thể kiểm tra quy tắc package hoặc module dependency trong CI. Ví dụ, module application được phép phụ thuộc domain và port của nó; module infrastructure được phép phụ thuộc application port; module application không được import package infrastructure. Cần điều chỉnh quy tắc theo cấu trúc thực tế của dự án.

## 11. Dấu hiệu hợp đồng đang nằm sai phía

Khi rà soát kiến trúc, hãy chú ý:

- Module nghiệp vụ import SDK, ORM hoặc kiểu dữ liệu của nhà cung cấp.
- Interface được đặt trong module hạ tầng nhưng lại mô tả nhu cầu của một use case nội bộ.
- Hợp đồng chứa tên bảng, câu lệnh SQL, HTTP header hoặc kiểu phản hồi của SDK dù caller không cần biết.
- Thay implementation buộc phải sửa chữ ký hoặc kiểu dữ liệu của module sử dụng.
- Caller phải gọi nhiều bước nội bộ theo đúng thứ tự để hoàn thành một thao tác.
- Một interface lớn khiến module phụ thuộc vào nhiều khả năng không liên quan.
- Unit test của nghiệp vụ phải mock class cụ thể của hạ tầng.
- Composition root không rõ ràng; module nghiệp vụ tự tìm hoặc tự tạo implementation.

Đây là dấu hiệu để điều tra. Có thể có trường hợp module hạ tầng cung cấp một abstraction dùng chung hợp lý, nhưng cần xác định ai sở hữu ngữ nghĩa của hợp đồng và ai chịu trách nhiệm khi nó thay đổi.

## 12. Quy trình đặt hợp đồng đúng chỗ

Khi thiết kế một ranh giới cộng tác mới hoặc refactor phụ thuộc hiện có, hãy thực hiện theo trình tự:

1. **Xác định nhu cầu.** Viết rõ use case cần khả năng gì, dữ liệu đầu vào và kết quả nào có ý nghĩa.
2. **Xác định chủ sở hữu ngữ nghĩa.** Module nào quyết định quy tắc và chịu trách nhiệm về hành vi mà caller cần?
3. **Định nghĩa port tối thiểu.** Đặt hợp đồng gần module sử dụng nếu đó là abstraction nội bộ; dùng kiểu dữ liệu của miền nghiệp vụ.
4. **Loại chi tiết triển khai khỏi hợp đồng.** Không để lộ kiểu SDK, ORM, schema lưu trữ hoặc cấu hình của provider trừ khi đó là cam kết có chủ đích.
5. **Viết adapter.** Đặt adapter ở phía tích hợp; chuyển đổi request, response và lỗi giữa hợp đồng nội bộ với API cụ thể.
6. **Lắp ghép tại composition root.** Chọn implementation và cung cấp qua dependency injection.
7. **Kiểm thử hợp đồng và hướng phụ thuộc.** Kiểm thử use case bằng fake, adapter bằng contract/integration test và module dependency bằng architecture test.
8. **Đánh giá quyền sở hữu API công khai.** Nếu tích hợp với dịch vụ bên ngoài, tôn trọng hợp đồng provider công bố và giữ port nội bộ của consumer riêng biệt.

Sau khi hoàn thành, hãy thử thay adapter bằng implementation khác trong môi trường kiểm thử. Nếu module nghiệp vụ vẫn biên dịch và hành vi theo hợp đồng không đổi, ranh giới đã giúp cô lập chi tiết triển khai.

## 13. Tình huống áp dụng: thay nhà cung cấp vận chuyển

Một ứng dụng cần lấy báo giá vận chuyển. Ban đầu, `CheckoutService` gọi trực tiếp `PartnerClient`, đọc `PartnerQuoteResponse` và xử lý mã trạng thái của đối tác. Sau này, doanh nghiệp muốn hỗ trợ nhà cung cấp thứ hai.

Nếu hợp đồng được đặt ở phía checkout, ứng dụng có thể định nghĩa:

```java
interface ShippingRateProvider {
    ShippingQuote quote(ShippingRequest request);
}
```

`PartnerOneShippingAdapter` và `PartnerTwoShippingAdapter` triển khai port này. Mỗi adapter chuyển đổi request nội bộ sang API của đối tác và ánh xạ response về `ShippingQuote`. `CheckoutService` chỉ chọn báo giá theo quy tắc nghiệp vụ của ứng dụng.

Nếu đối tác thứ hai có cách biểu diễn thời gian giao hàng hoặc phụ phí khác, adapter xử lý khác biệt. Nếu hai nhà cung cấp có ngữ nghĩa không thể quy đổi tương đương, hợp đồng cần mở rộng một cách có chủ đích hoặc use case cần thể hiện sự khác biệt. Không nên ép mọi khác biệt vào một trường chung mơ hồ chỉ để giữ interface không đổi.

## Ghi nhớ

Với abstraction nội bộ, hãy đặt hợp đồng ở phía module có nhu cầu và sở hữu ngữ nghĩa của thao tác. Module nghiệp vụ định nghĩa port bằng ngôn ngữ của nó; adapter ở phía hạ tầng triển khai port và chuyển đổi sang SDK, cơ sở dữ liệu hoặc API cụ thể. Composition root kết nối implementation qua dependency injection. Hướng phụ thuộc mã nguồn có thể hướng vào abstraction trong khi luồng gọi runtime đi ra adapter. Với API công khai, provider vẫn sở hữu và quản lý hợp đồng dịch vụ; consumer có thể tạo port nội bộ và adapter riêng để bảo vệ use case của mình. Hợp đồng chỉ có giá trị khi nó mô tả đúng nhu cầu, không để lộ chi tiết không cần thiết và được kiểm thử bằng các implementation có thể thay thế.
