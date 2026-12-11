# Tránh đảo ngược phụ thuộc chỉ để đáp ứng quy tắc hình thức

Dependency Inversion Principle (DIP) giúp module chứa chính sách nghiệp vụ ít bị chi phối bởi chi tiết kỹ thuật dễ thay đổi. Tuy nhiên, áp dụng DIP không có nghĩa là phải tạo interface cho mọi class, đặt thêm adapter giữa mọi lời gọi hoặc đưa tất cả phụ thuộc qua một container dependency injection. Nếu một abstraction không bảo vệ ranh giới thay đổi, không diễn đạt nhu cầu thực tế và chỉ chuyển tiếp lời gọi, nó có thể làm thiết kế khó hiểu hơn.

Mục tiêu của loose coupling là kiểm soát những phụ thuộc có thể làm thay đổi lan rộng. Vì vậy, cần áp dụng DIP tại nơi hướng phụ thuộc thực sự gây rủi ro: giữa chính sách nghiệp vụ và chi tiết triển khai, giữa các module có quyền sở hữu khác nhau hoặc tại ranh giới cần thay thế và kiểm thử độc lập. Một lớp nhỏ, ổn định và thuộc cùng module có thể được sử dụng trực tiếp mà không cần thêm interface.

Sau bài học này, bạn có thể:

- Giải thích mục đích của DIP và phân biệt nguyên lý này với việc tạo interface một cách máy móc.
- Nhận diện abstraction không có giá trị và các lớp trung gian chỉ chuyển tiếp lời gọi.
- Đánh giá độ biến động, quyền sở hữu, khả năng thay thế và chi phí của một ranh giới.
- Chọn khi nào cần port, adapter và dependency injection, khi nào có thể dùng implementation trực tiếp.
- Refactor theo hướng đơn giản nhưng vẫn bảo vệ được chính sách nghiệp vụ khỏi chi tiết dễ thay đổi.

## 1. DIP giải quyết vấn đề gì?

Trong một thiết kế phụ thuộc trực tiếp, module nghiệp vụ cấp cao có thể tham chiếu đến class cụ thể của thư viện, cơ sở dữ liệu hoặc nhà cung cấp. Khi chi tiết đó thay đổi, module nghiệp vụ cũng có thể phải sửa dù quy tắc nghiệp vụ không đổi.

Ví dụ, `CheckoutService` tự tạo client của nhà cung cấp thanh toán:

```java
final class CheckoutService {
    private final VendorPaymentClient client = new VendorPaymentClient();

    Receipt pay(Order order) {
        VendorPaymentResponse response = client.charge(order.total());
        return new Receipt(response.transactionReference());
    }
}
```

Lớp nghiệp vụ biết tên SDK, cách khởi tạo và kiểu phản hồi của nhà cung cấp. Nếu đổi SDK hoặc cần một implementation giả cho kiểm thử, `CheckoutService` phải hiểu thêm các chi tiết đó.

DIP đề xuất hai ý chính:

- Module cấp cao chứa chính sách không nên phụ thuộc trực tiếp vào module cấp thấp chứa chi tiết. Cả hai nên phụ thuộc vào abstraction phù hợp.
- Abstraction không nên phụ thuộc vào chi tiết; chi tiết nên phụ thuộc vào abstraction.

Một cách tổ chức thường dùng là để module nghiệp vụ định nghĩa port thể hiện điều nó cần; adapter ở phía hạ tầng triển khai port và kết nối tới SDK. Khi đó, thay SDK có thể chỉ yêu cầu thay adapter.

```mermaid
flowchart LR
    UseCase[CheckoutService] --> Port[PaymentGateway]
    Adapter[VendorPaymentAdapter] -. triển khai .-> Port
    Adapter --> SDK[Vendor SDK]
```

DIP nói về **hướng phụ thuộc và quyền sở hữu abstraction**. Nó không quy định rằng mọi class phải có interface riêng, mọi lời gọi phải qua adapter hoặc mọi object phải được tạo bằng framework DI.

## 2. Interface không tự động tạo ra loose coupling

Xét một class có interface được tạo chỉ để phản chiếu implementation:

```java
interface InvoiceFormatter {
    String format(Invoice invoice);
}

final class DefaultInvoiceFormatter implements InvoiceFormatter {
    public String format(Invoice invoice) {
        return invoice.number() + " - " + invoice.total();
    }
}
```

Nếu `InvoiceFormatter` và `DefaultInvoiceFormatter` luôn thuộc cùng một module, thay đổi cùng nhau và không có nhu cầu thay thế hoặc kiểm thử riêng, interface có thể chỉ thêm một lớp định danh. Người đọc phải lần từ interface sang implementation để hiểu một hành vi đơn giản.

Một interface cũng không hữu ích nếu nó để lộ toàn bộ chi tiết của implementation:

```java
interface VendorPaymentClientFacade {
    VendorPaymentResponse createVendorCharge(
        VendorChargeRequest request
    );
}
```

Tên, tham số và kiểu trả về vẫn gắn chặt với nhà cung cấp. Caller vẫn phụ thuộc vào mô hình SDK dù đã đi qua interface.

Abstraction có giá trị khi nó mô tả một khả năng hoặc hợp đồng mà bên sử dụng cần, đồng thời giữ kín những quyết định triển khai mà bên sử dụng không cần biết. Chỉ thêm từ khóa `interface` không bảo đảm điều đó.

## 3. Ví dụ không cần đảo ngược phụ thuộc: quy tắc tính thuế ổn định trong module

Giả sử ứng dụng có một phép tính thuế đơn giản, thuần túy và được sử dụng trong cùng module:

```java
final class VatCalculator {
    Money calculate(Money netAmount, Rate rate) {
        return netAmount.multiply(rate);
    }
}

final class InvoiceService {
    private final VatCalculator vatCalculator = new VatCalculator();

    Invoice createInvoice(Order order, Rate vatRate) {
        Money tax = vatCalculator.calculate(order.netAmount(), vatRate);
        return Invoice.create(order, tax);
    }
}
```

Nếu `VatCalculator` là logic nội bộ ổn định, không truy cập hạ tầng và thay đổi cùng chính sách lập hóa đơn, việc sử dụng trực tiếp có thể là lựa chọn đơn giản. Ta vẫn có thể kiểm thử `InvoiceService` và `VatCalculator` bằng unit test. Không nhất thiết phải tạo `VatCalculationPort`, `DefaultVatCalculatorAdapter` và một binding DI chỉ để tuân thủ hình thức.

Điều này không có nghĩa quy tắc thuế sẽ không bao giờ thay đổi. Nếu hệ thống cần hỗ trợ nhiều chính sách thuế theo quốc gia, cấu hình động hoặc thay đổi độc lập theo sản phẩm, ranh giới abstraction có thể trở nên hữu ích. Quyết định phụ thuộc vào nhu cầu và đường thay đổi thực tế.

## 4. Ví dụ cần đảo ngược phụ thuộc: tỷ giá từ dịch vụ bên ngoài

Giả sử `InvoiceService` cần tỷ giá từ nhà cung cấp bên ngoài. Đây là chi tiết có thể thay đổi do nhà cung cấp, giao thức, xác thực, timeout hoặc chính sách cache. Module nghiệp vụ chỉ cần khả năng “lấy tỷ giá giữa hai loại tiền tại một thời điểm”.

Định nghĩa port theo nhu cầu nghiệp vụ:

```java
interface ExchangeRateProvider {
    ExchangeRate rate(Currency base, Currency quote, Instant at);
}
```

Module nghiệp vụ phụ thuộc vào port:

```java
final class InvoiceService {
    private final ExchangeRateProvider rates;

    InvoiceService(ExchangeRateProvider rates) {
        this.rates = rates;
    }

    Invoice createInvoice(Order order, Currency invoiceCurrency) {
        ExchangeRate rate = rates.rate(
            order.currency(),
            invoiceCurrency,
            Instant.now()
        );
        Money converted = rate.convert(order.total());
        return Invoice.withTotal(order, converted);
    }
}
```

Adapter hạ tầng chuyển đổi API bên ngoài sang hợp đồng của ứng dụng:

```java
final class PartnerExchangeRateAdapter implements ExchangeRateProvider {
    private final PartnerRateClient client;

    PartnerExchangeRateAdapter(PartnerRateClient client) {
        this.client = client;
    }

    public ExchangeRate rate(Currency base, Currency quote, Instant at) {
        PartnerRateResponse response = client.fetchRate(
            base.code(), quote.code(), at
        );
        return new ExchangeRate(
            base,
            quote,
            response.value(),
            response.timestamp()
        );
    }
}
```

Nếu thay nhà cung cấp, `InvoiceService` vẫn dùng `ExchangeRateProvider`. Adapter mới chịu trách nhiệm chuyển đổi API, kiểu dữ liệu và lỗi của nhà cung cấp. Đây là một ranh giới có giá trị vì nó cô lập một chi tiết bên ngoài dễ biến động khỏi chính sách lập hóa đơn.

## 5. Khi nào abstraction thực sự có giá trị?

Đừng chỉ hỏi “class này có interface chưa?”. Hãy hỏi abstraction có bảo vệ một quyết định hoặc quyền sở hữu nào không.

| Tín hiệu | Khả năng nên tạo abstraction |
|---|---|
| Module nghiệp vụ phụ thuộc vào SDK, ORM hoặc API bên ngoài | Cao: cần cô lập chi tiết tích hợp |
| Có nhiều implementation hợp lệ cần thay thế | Cao: hợp đồng giúp caller không phụ thuộc implementation cụ thể |
| Cần kiểm thử chính sách nghiệp vụ mà không khởi tạo hạ tầng | Có thể cao: port cho phép dùng fake có ngữ nghĩa |
| Module có quyền sở hữu hoặc nhịp thay đổi độc lập | Cao: hợp đồng giúp kiểm soát thay đổi giữa các module |
| Một class nhỏ, thuần túy, ổn định trong cùng module | Thấp: gọi trực tiếp thường đủ |
| Interface chỉ lặp lại tên và kiểu của implementation | Thấp: abstraction chưa che giấu quyết định nào |
| Chỉ có một implementation hiện tại | Chưa đủ để quyết định; xem xét biến động, ranh giới và kiểm thử |

Số lượng implementation không phải tiêu chí duy nhất. Một port có một adapter vẫn có thể hữu ích nếu nó ngăn module nghiệp vụ phụ thuộc vào nhà cung cấp biến động. Ngược lại, có nhiều class triển khai một interface không tự chứng minh interface đó là abstraction tốt.

## 6. Một implementation duy nhất có phải dấu hiệu thiết kế sai?

Không. Một abstraction có thể chỉ có một implementation nhưng vẫn bảo vệ ranh giới quan trọng. Ví dụ, `PaymentGateway` có thể chỉ có `StripePaymentAdapter` trong môi trường sản xuất, nhưng port vẫn giúp module nghiệp vụ độc lập với SDK và cho phép kiểm thử bằng fake.

Ngược lại, tạo interface cho một class ổn định chỉ vì “sau này có thể có implementation thứ hai” thường là lý do chưa đủ. Mọi abstraction đều có chi phí: thêm kiểu, cấu hình, tài liệu, mapping và điểm điều hướng khi đọc mã.

Hãy cân nhắc bằng chứng hiện tại:

- Có thay đổi nhà cung cấp hoặc triển khai trong kế hoạch/hồ sơ lịch sử không?
- Module nghiệp vụ có đang tham chiếu kiểu hoặc lỗi riêng của implementation không?
- Việc kiểm thử có cần khởi tạo hạ tầng thật chỉ để kiểm tra một quy tắc không?
- Có khả năng thay thế implementation mà không thay đổi ngữ nghĩa nghiệp vụ không?

Nếu chưa có nhu cầu thực tế, có thể giữ implementation trực tiếp và tạo abstraction khi một ranh giới thay đổi xuất hiện. Refactor sau này cần dựa trên hợp đồng rõ ràng, không phải dự báo mơ hồ.

## 7. Phân biệt DIP với Dependency Injection

DIP và Dependency Injection (DI) có liên quan nhưng không phải cùng một khái niệm:

| Khái niệm | Vai trò |
|---|---|
| Dependency Inversion Principle | Nguyên tắc thiết kế về hướng phụ thuộc giữa chính sách và chi tiết |
| Dependency Injection | Kỹ thuật cung cấp phụ thuộc từ bên ngoài thay vì để object tự tạo/tìm chúng |
| Composition root | Nơi lắp ghép implementation cụ thể với các abstraction |
| Adapter | Thành phần chuyển đổi giữa hợp đồng nội bộ và API/SDK bên ngoài |

Có thể áp dụng DIP mà không cần framework DI: khởi tạo adapter trong bootstrap rồi truyền qua constructor. Cũng có thể dùng DI container nhưng thiết kế vẫn phụ thuộc chặt nếu service nhận một class cụ thể hoặc một service locator toàn cục.

```java
ExchangeRateProvider provider = new PartnerExchangeRateAdapter(client);
InvoiceService invoices = new InvoiceService(provider);
```

Đây đã là constructor injection dù không có framework. DI là cơ chế lắp ghép; chất lượng của abstraction và hướng phụ thuộc vẫn phải được thiết kế riêng.

## 8. Dấu hiệu đang đảo ngược phụ thuộc chỉ để đáp ứng hình thức

Một số dấu hiệu thường gặp:

- Mỗi class đều có một interface cùng tên và một implementation duy nhất, dù không có ranh giới thay đổi hoặc quyền sở hữu rõ.
- Interface chỉ lặp lại chữ ký của class và không diễn đạt nhu cầu của caller.
- Adapter chỉ gọi đúng một phương thức rồi trả nguyên kết quả, không chuyển đổi, bảo vệ hay cô lập điều gì.
- Nhiều lớp wrapper làm luồng gọi dài hơn nhưng không có trách nhiệm riêng.
- Container DI và cấu hình binding trở nên phức tạp hơn chính logic nghiệp vụ.
- Test phải mock nhiều interface nội bộ chỉ để xác minh một thao tác đơn giản.
- Hợp đồng được đặt ở module hạ tầng nhưng lại chứa chính sách hoặc ngôn ngữ của module nghiệp vụ.
- Thay đổi một quy tắc nhỏ buộc phải cập nhật interface, adapter, DTO và cấu hình dù không có ranh giới bên ngoài nào thay đổi.

Đây là dấu hiệu cần xem xét, không phải quy tắc cứng. Một adapter ngắn vẫn có thể cần thiết nếu nó là ranh giới giữa hai mô hình độc lập. Một interface một implementation vẫn có thể hợp lý nếu nó che giấu SDK dễ biến động.

## 9. Đánh giá chi phí của abstraction

Trước khi thêm một abstraction, hãy cân nhắc cả lợi ích lẫn chi phí:

| Khía cạnh | Lợi ích có thể có | Chi phí có thể có |
|---|---|---|
| Thay implementation | Caller không phải đổi khi chi tiết thay đổi | Cần duy trì nhiều adapter hoặc binding |
| Kiểm thử | Có thể dùng fake/stub ở ranh giới | Fake phải giữ đúng ngữ nghĩa; mock quá nhiều làm test mong manh |
| Quyền sở hữu | Hợp đồng rõ ai cần và ai cung cấp | Cần thống nhất versioning và thay đổi hợp đồng |
| Đọc mã | Ranh giới rõ, trách nhiệm dễ xác định | Phải điều hướng qua interface, adapter và cấu hình |
| Dữ liệu | Có thể chuyển đổi sang mô hình ổn định | Phát sinh DTO, mapper và chi phí sao chép |
| Kiến trúc | Cô lập chính sách khỏi hạ tầng | Có thể tạo indirection và cấu trúc dư thừa |

Một abstraction tốt giảm tổng chi phí thay đổi và hiểu hệ thống. Một abstraction hình thức chỉ chuyển chi phí từ chỗ này sang chỗ khác.

## 10. Cách quyết định theo ranh giới thay đổi

Khi cân nhắc tạo hoặc giữ một interface, hãy thực hiện các bước sau:

1. **Xác định chính sách cấp cao.** Thành phần nào chứa quy tắc nghiệp vụ cần được bảo vệ?
2. **Tìm chi tiết dễ thay đổi.** Đó là SDK, cơ sở dữ liệu, filesystem, message broker, framework hay một thuật toán có nhiều biến thể?
3. **Xác định chủ sở hữu nhu cầu.** Module nào cần khả năng đó và có ngôn ngữ để mô tả hợp đồng?
4. **Viết hợp đồng tối thiểu.** Chỉ đưa vào thao tác, dữ liệu, kết quả và lỗi mà caller cần.
5. **Kiểm tra abstraction có che giấu chi tiết không.** Nếu kiểu SDK hoặc cấu trúc lưu trữ vẫn xuất hiện, ranh giới chưa hoàn chỉnh.
6. **Đánh giá chi phí.** Cân nhắc mapper, adapter, cấu hình, test và độ khó khi lần theo luồng.
7. **Chọn cách cung cấp phụ thuộc.** Dùng constructor injection hoặc composition root nếu cần tách việc tạo implementation khỏi việc sử dụng.
8. **Kiểm chứng bằng thay đổi hoặc kiểm thử.** Thay implementation giả định và xác nhận chính sách nghiệp vụ vẫn giữ nguyên.

Nếu không xác định được thay đổi nào được cô lập hoặc nhu cầu nào được biểu diễn, chưa có lý do rõ để thêm abstraction. Có thể giữ thiết kế đơn giản và xem xét lại khi hệ thống có nhu cầu thực tế.

## 11. Ví dụ: interface cho mọi class hay chỉ cho ranh giới cần bảo vệ?

Một module lập hóa đơn có ba thành phần:

- `InvoiceNumberFormatter`: định dạng mã hóa đơn theo một quy tắc nội bộ ổn định.
- `InvoiceTotalCalculator`: tính tổng tiền từ các dòng hóa đơn.
- `ExchangeRateProvider`: lấy tỷ giá từ hệ thống bên ngoài.

Không nhất thiết phải tạo `InvoiceNumberFormatterPort` và `InvoiceTotalCalculatorPort` nếu hai thành phần đầu là logic thuần túy, ổn định và cùng thay đổi với module lập hóa đơn. Chúng có thể là class nội bộ được gọi trực tiếp và kiểm thử độc lập.

`ExchangeRateProvider` có lý do khác: nó che giấu API bên ngoài, có thể thay nhà cung cấp, có timeout và lỗi mạng, đồng thời cần fake để kiểm thử nghiệp vụ. Abstraction này bảo vệ một ranh giới thực tế.

```mermaid
flowchart TD
    Invoice[InvoiceService]
    Formatter[InvoiceNumberFormatter]
    Calculator[InvoiceTotalCalculator]
    Port[ExchangeRateProvider]
    Adapter[PartnerRateAdapter]
    External[External rate API]
    Invoice --> Formatter
    Invoice --> Calculator
    Invoice --> Port
    Adapter -. triển khai .-> Port
    Adapter --> External
```

Thiết kế có thể kết hợp lời gọi trực tiếp cho chi tiết nội bộ ổn định và DIP tại ranh giới bên ngoài. Điều này tránh áp dụng một quy tắc đồng nhất cho những phụ thuộc có bản chất khác nhau.

## 12. Kiểm thử để xác nhận abstraction có giá trị

Kiểm thử cần chứng minh hợp đồng giúp caller độc lập với implementation, không chỉ chứng minh interface tồn tại.

| Loại kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Unit test của chính sách | Quy tắc nghiệp vụ hoạt động đúng với hợp đồng | `InvoiceService` tính tiền theo `ExchangeRateProvider` giả |
| Contract test | Adapter tuân thủ hợp đồng chung | Adapter ánh xạ tỷ giá, thời điểm và lỗi đúng |
| Integration test | Adapter hoạt động với SDK hoặc API thực/sandbox | Request và response tương thích với nhà cung cấp |
| Architecture test | Hướng phụ thuộc được giữ đúng | Module application không import package infrastructure |
| Thử thay implementation | Caller không cần sửa khi thay adapter tương thích | Thay `PartnerRateAdapter` bằng `BackupRateAdapter` trong cấu hình kiểm thử |

Nếu unit test của `InvoiceService` vẫn phải tạo kiểu response của nhà cung cấp hoặc mock sâu vào SDK, abstraction chưa đủ độc lập. Nếu test chỉ xác minh `InvoiceService` gọi đúng một wrapper mà không kiểm tra kết quả nghiệp vụ, test có thể đang khóa cấu trúc thay vì bảo vệ hành vi.

## 13. Những câu hỏi nên đặt trước khi thêm interface

Trước khi tạo interface hoặc adapter, hãy tự hỏi:

- Module nào cần khả năng này và hợp đồng có thể được diễn đạt bằng ngôn ngữ của module đó không?
- Chi tiết nào có khả năng thay đổi độc lập?
- Nếu không tạo abstraction, thay đổi cụ thể nào sẽ lan sang caller?
- Interface có che giấu kiểu dữ liệu, lỗi và quy ước của implementation không?
- Có cần nhiều implementation, fake hoặc kiểm thử độc lập không?
- Chi phí thêm abstraction có nhỏ hơn lợi ích cô lập thay đổi không?
- Một class nội bộ đơn giản hoặc function parameter có thể đáp ứng nhu cầu với ít indirection hơn không?

Nếu câu trả lời cho các câu hỏi về ranh giới và thay đổi đều mơ hồ, hãy tránh tạo thêm lớp chỉ vì quy ước dự án nói “mọi service phải có interface”. Quy ước có thể giúp thống nhất, nhưng không thay thế đánh giá thiết kế.

## Ghi nhớ

DIP bảo vệ chính sách cấp cao khỏi chi tiết triển khai bằng cách hướng phụ thuộc mã nguồn về abstraction phù hợp. Nó không yêu cầu interface cho mọi class, cũng không đồng nghĩa với việc phải dùng framework dependency injection. Hãy tạo abstraction khi nó diễn đạt nhu cầu của bên sử dụng, bảo vệ một ranh giới thay đổi, hỗ trợ thay thế hoặc kiểm thử độc lập. Với logic nội bộ nhỏ, ổn định và cùng quyền sở hữu, gọi trực tiếp có thể rõ ràng hơn. Đánh giá cả lợi ích và chi phí của port, adapter, DTO, cấu hình và indirection; kiểm chứng bằng khả năng thay implementation mà không làm thay đổi chính sách nghiệp vụ.
