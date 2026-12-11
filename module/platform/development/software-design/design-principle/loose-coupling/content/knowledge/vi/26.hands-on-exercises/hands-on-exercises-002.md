# Vẽ đồ thị phụ thuộc và chọn một kịch bản thay đổi

Bài thực hành này giúp bạn biến một codebase thành đồ thị phụ thuộc có thể phân tích, sau đó dùng đồ thị để dự đoán tác động của một thay đổi triển khai cụ thể. Bạn sẽ phân biệt phụ thuộc ở mã nguồn với luồng gọi khi chạy, tìm các thành phần bị ảnh hưởng trực tiếp và bắc cầu, rồi chọn một điểm cần cải thiện để giảm tác động dây chuyền.

Trong thiết kế thành phần liên kết lỏng, mục tiêu là giữ hợp đồng cộng tác rõ ràng để implementation có thể thay đổi mà consumer không phải biết chi tiết bên trong. Vẽ đồ thị là một cách kiểm tra xem hợp đồng và ranh giới hiện tại có thực sự giới hạn thay đổi hay không. Đồ thị không tự đưa ra quyết định thiết kế; nó cung cấp bằng chứng để bạn chọn đúng kịch bản và giải thích trade-off.

Bạn sẽ làm việc với một ứng dụng đặt hàng giả định. Ứng dụng đang phụ thuộc trực tiếp vào một số implementation cụ thể: repository JDBC, payment SDK và bộ tính thuế mặc định. Một số thành phần dùng chung repository. Nhiệm vụ của bạn là dựng đồ thị hiện trạng, chọn một thay đổi có ý nghĩa, xác định phạm vi ảnh hưởng và đề xuất cách thay đổi boundary.

Sau khi hoàn thành, bạn có thể:

- Liệt kê node và dependency từ package/class được cung cấp.
- Vẽ riêng compile-time dependency graph và runtime call graph.
- Phân biệt cạnh trực tiếp, cạnh bắc cầu và tài nguyên dùng chung.
- Dự đoán file, package, test và module cần thay đổi theo một kịch bản cụ thể.
- Chọn kịch bản refactor dựa trên tần suất, phạm vi ảnh hưởng và rủi ro.
- Đề xuất port/adapter hoặc thay đổi ownership mà không tạo abstraction hình thức.
- Nêu cách kiểm chứng rằng thay đổi đã giới hạn coupling như dự kiến.

## 1. Bối cảnh bài tập

Hãy giả định bạn đang làm việc với ứng dụng `Order Platform`. Ứng dụng nhận yêu cầu đặt hàng, tính thuế, thu tiền, lưu đơn và tạo báo cáo hóa đơn.

Codebase hiện có cấu trúc rút gọn:

```text
com.acme.orders
  web
    OrderController
  application
    PlaceOrder
  domain
    Order
    OrderId
    Money
  persistence
    JdbcOrderRepository
  payment
    AcmePayClient
  tax
    StandardTaxCalculator
    TaxRules
  reporting
    InvoiceReport
  bootstrap
    ApplicationConfig
```

Các thành phần có trách nhiệm như sau:

| Thành phần | Trách nhiệm | Chi tiết đáng chú ý |
|---|---|---|
| `OrderController` | Nhận HTTP request và gọi use case | Không sở hữu quy tắc đặt hàng |
| `PlaceOrder` | Điều phối use case đặt hàng | Tạo trực tiếp `JdbcOrderRepository`, gọi `AcmePayClient` và `StandardTaxCalculator` |
| `Order` | Giữ trạng thái và invariant đơn hàng | Model nghiệp vụ thuần Java |
| `JdbcOrderRepository` | Lưu và đọc đơn hàng | Dùng JDBC và `DataSource` |
| `AcmePayClient` | Gọi nhà cung cấp thanh toán | Dùng request/response và exception riêng của SDK |
| `StandardTaxCalculator` | Tính thuế | Dùng `TaxRules` và `Order` |
| `InvoiceReport` | Đọc đơn để tạo dữ liệu báo cáo | Dùng trực tiếp `JdbcOrderRepository` |
| `ApplicationConfig` | Khởi tạo và kết nối các thành phần | Composition root của ứng dụng |

Đoạn code sau mô tả các phụ thuộc quan trọng trong hiện trạng. Đây là mã minh họa để phân tích kiến trúc; không cần biên dịch thành một ứng dụng hoàn chỉnh.

```java
final class PlaceOrder {
    private final JdbcOrderRepository orders = new JdbcOrderRepository();
    private final AcmePayClient payments = new AcmePayClient();
    private final StandardTaxCalculator taxes = new StandardTaxCalculator();

    Receipt execute(Order order) {
        Money tax = taxes.calculate(order);
        VendorChargeResponse payment = payments.charge(
            new VendorChargeRequest(order.total().add(tax).amount())
        );
        orders.save(order.confirm(payment.transactionId(), tax));
        return new Receipt(order.id(), payment.transactionId());
    }
}
```

`InvoiceReport` cũng dùng implementation cụ thể:

```java
final class InvoiceReport {
    private final JdbcOrderRepository orders = new JdbcOrderRepository();

    InvoiceData create(OrderId id) {
        Order order = orders.findById(id).orElseThrow();
        return InvoiceData.from(order);
    }
}
```

Các dấu hiệu coupling cần điều tra:

- `PlaceOrder` tự tạo repository và payment client.
- Application biết kiểu request/response của payment vendor.
- `InvoiceReport` phụ thuộc trực tiếp vào repository JDBC.
- Test của `PlaceOrder` khó thay database và payment SDK nếu không sửa code.
- `ApplicationConfig` chưa phải nơi duy nhất quyết định implementation vì một số dependency được tạo bên trong class.

## 2. Quy ước khi vẽ đồ thị

Một đồ thị hữu ích cần nói rõ nó biểu diễn quan hệ nào. Không trộn dependency ở mã nguồn với luồng gọi khi chạy trong cùng một loại cạnh mà không có chú giải.

### Compile-time dependency graph

Dùng mũi tên `A --> B` để nói **mã nguồn hoặc bytecode của A phụ thuộc vào B**. Ví dụ, `PlaceOrder --> AcmePayClient` nghĩa là `PlaceOrder` tham chiếu kiểu hoặc API của `AcmePayClient`.

Đưa vào đồ thị các quan hệ như:

- Import hoặc tham chiếu kiểu trong field, parameter, return type.
- Tạo instance của class cụ thể.
- Kế thừa hoặc triển khai interface.
- Gọi static method hoặc dùng annotation có ý nghĩa compile-time.
- Phụ thuộc vào package/module được khai báo trong build.

Không đưa một dependency chỉ xuất hiện trong cấu hình runtime vào compile-time graph nếu mã nguồn không tham chiếu tới nó. Hãy ghi riêng nếu có dependency động qua reflection hoặc cấu hình.

### Runtime call graph

Dùng mũi tên `A --> B` để nói **khi thực hiện kịch bản, A gọi hoặc sử dụng B**. Luồng gọi có thể khác hướng compile-time dependency. Ví dụ, trong Dependency Inversion, adapter triển khai port mà application sở hữu; application phụ thuộc vào port ở compile time, nhưng khi chạy lời gọi đi từ application tới adapter.

Đưa vào runtime graph:

- Method call trong luồng nghiệp vụ.
- Truy cập database, file, queue hoặc network.
- Callback/event nếu có trong kịch bản.
- Resource dùng chung có thể tạo failure propagation.

### Ký hiệu đề xuất

| Ký hiệu | Ý nghĩa |
|---|---|
| `A --> B` trong compile-time graph | A phụ thuộc vào kiểu/API của B |
| `A -.-> B` trong runtime graph | A gọi hoặc sử dụng B trong kịch bản |
| Node hình trụ | Database hoặc resource lưu trữ |
| Node adapter | Chi tiết tích hợp/hạ tầng |
| Node port/interface | Hợp đồng mà consumer cần |
| Nét đậm hoặc nhãn `change` | Thành phần cần thay đổi trong kịch bản |

Bạn có thể dùng Mermaid, draw.io, giấy hoặc bất kỳ công cụ nào. Điều quan trọng là ghi rõ hướng mũi tên và loại quan hệ.

## 3. Nhiệm vụ A — Liệt kê node và cạnh trực tiếp

Đọc phần bối cảnh và code mẫu. Tạo bảng có ít nhất các cột:

| Node | Loại | Phụ thuộc trực tiếp vào | Lý do |
|---|---|---|---|
| `OrderController` | Inbound adapter | Điền vào | Điền vào |
| `PlaceOrder` | Application use case | Điền vào | Điền vào |
| `Order` | Domain model | Điền vào | Điền vào |
| `JdbcOrderRepository` | Persistence adapter | Điền vào | Điền vào |
| `AcmePayClient` | Vendor integration | Điền vào | Điền vào |
| `StandardTaxCalculator` | Domain/application service | Điền vào | Điền vào |
| `InvoiceReport` | Reporting component | Điền vào | Điền vào |
| `ApplicationConfig` | Composition root | Điền vào | Điền vào |

Hãy phân biệt:

- Dependency đã được thể hiện rõ trong code.
- Dependency suy ra từ trách nhiệm được mô tả nhưng chưa có đủ bằng chứng trong code.
- Dependency runtime tới resource như database hoặc payment endpoint.

Không tự thêm node chỉ vì thường thấy trong một kiến trúc khác. Nếu một quan hệ chưa rõ, ghi `cần xác minh` và nêu bằng chứng cần tìm.

## 4. Nhiệm vụ B — Vẽ compile-time dependency graph hiện trạng

Vẽ đồ thị package/class cho codebase hiện tại. Ít nhất phải có các cạnh sau nếu chúng được hỗ trợ bởi code mẫu:

- `OrderController` phụ thuộc `PlaceOrder`.
- `PlaceOrder` phụ thuộc `Order`.
- `PlaceOrder` phụ thuộc `JdbcOrderRepository`.
- `PlaceOrder` phụ thuộc `AcmePayClient`.
- `PlaceOrder` phụ thuộc `StandardTaxCalculator`.
- `StandardTaxCalculator` phụ thuộc `Order` và `TaxRules`.
- `InvoiceReport` phụ thuộc `JdbcOrderRepository` và các domain type cần thiết.
- `JdbcOrderRepository` phụ thuộc `Order` và API JDBC.

Mẫu đồ thị khởi đầu để bạn kiểm tra và hoàn thiện:

```mermaid
flowchart TD
    Controller[OrderController] --> Place[PlaceOrder]
    Place --> Order[Order]
    Place --> Jdbc[JdbcOrderRepository]
    Place --> Pay[AcmePayClient]
    Place --> Tax[StandardTaxCalculator]
    Tax --> Rules[TaxRules]
    Tax --> Order
    Report[InvoiceReport] --> Jdbc
    Report --> Order
    Jdbc --> Order
    Jdbc --> DataSource[JDBC / DataSource API]
```

Đây là đồ thị rút gọn theo dữ liệu được cung cấp. Nếu code thực tế có thêm dependency, hãy bổ sung với lý do. Nếu một cạnh trong đồ thị không được code hoặc đề bài hỗ trợ, hãy đánh dấu giả định thay vì trình bày như sự thật.

Sau khi vẽ, trả lời:

1. Node nào có fan-out lớn nhất?
2. Node nào có nhiều consumer trực tiếp nhất?
3. Có dependency nào đi ngược hướng dự kiến giữa application/domain và adapter không?
4. Có implementation cụ thể nào bị nhiều consumer biết đến không?
5. Thay đổi nào có thể lan tới `InvoiceReport` dù use case đặt hàng không thay đổi?

## 5. Nhiệm vụ C — Vẽ runtime call graph cho một luồng đặt hàng

Compile-time graph cho biết ai biết kiểu của ai. Bây giờ vẽ runtime call graph cho kịch bản `POST /orders` thành công.

Luồng dự kiến:

1. `OrderController` nhận request và tạo/nhận `Order` hợp lệ.
2. Controller gọi `PlaceOrder.execute()`.
3. `PlaceOrder` gọi `StandardTaxCalculator.calculate()`.
4. `PlaceOrder` gọi `AcmePayClient.charge()`.
5. `PlaceOrder` gọi `JdbcOrderRepository.save()`.
6. Repository ghi vào database.
7. Use case trả receipt cho controller.

Vẽ các lời gọi theo thứ tự. Đánh dấu những thao tác có side effect và resource bên ngoài. Trả lời thêm:

- Nếu payment provider timeout sau khi đã nhận giao dịch, trạng thái nào chưa xác định?
- Nếu database lỗi sau khi payment thành công, cần xử lý đối soát hoặc compensation nào?
- Nếu `StandardTaxCalculator` thay đổi công thức nhưng giữ cùng contract, thành phần nào cần biết?
- Runtime graph có thể vẫn gọi một adapter dù compile-time graph chỉ biết interface trong thiết kế sau refactor như thế nào?

Không cần thiết kế lại toàn bộ workflow thanh toán trong bài tập này. Hãy ghi các rủi ro để phân biệt coupling cấu trúc với coupling thời gian/trạng thái.

## 6. Nhiệm vụ D — Chọn một kịch bản thay đổi

Chọn **một** trong các kịch bản sau để phân tích sâu. Bạn có thể chọn kịch bản khác nếu giải thích được lý do và giữ phạm vi tương đương.

| Kịch bản | Thay đổi dự kiến | Tín hiệu coupling cần điều tra |
|---|---|---|
| A. Thay payment provider | Chuyển từ AcmePay sang một nhà cung cấp khác | `PlaceOrder` biết SDK, vendor request/response và exception |
| B. Thay công nghệ lưu trữ | Chuyển repository từ JDBC sang document database | `PlaceOrder` và `InvoiceReport` phụ thuộc `JdbcOrderRepository` |
| C. Thay chính sách thuế | Thêm chính sách thuế theo vùng hoặc loại khách hàng | `PlaceOrder` phụ thuộc `StandardTaxCalculator` cụ thể |
| D. Thay cấu trúc Order | Thêm trạng thái nghiệp vụ và thay cách biểu diễn dữ liệu | Consumer có thể biết quá nhiều field hoặc trạng thái nội bộ |

Để chọn kịch bản, đánh giá bốn yếu tố từ 1 đến 3:

- **Tần suất:** thay đổi này thường xuyên đến mức nào?
- **Phạm vi:** có bao nhiêu node trực tiếp và bắc cầu bị ảnh hưởng?
- **Chi phí:** cần sửa/test/deploy bao nhiêu phần hoặc team?
- **Rủi ro:** nếu bỏ sót một consumer, hậu quả nghiêm trọng đến đâu?

Không cần giả vờ có số liệu production. Dùng giả định của bài tập và ghi rõ giả định. Nếu hai kịch bản có điểm gần nhau, chọn kịch bản có bằng chứng coupling cụ thể hơn trong code.

## 7. Nhiệm vụ E — Truy vết tác động trực tiếp và bắc cầu

Với kịch bản đã chọn, lập hai danh sách:

**Tác động trực tiếp** là thành phần có dependency tới API/implementation thay đổi hoặc trực tiếp gọi capability đó.

**Tác động bắc cầu** là thành phần có thể phải thay đổi do một thành phần trực tiếp thay đổi, do contract lộ ra ngoài, do test/configuration hoặc do thứ tự triển khai.

Ví dụ nếu chọn thay payment provider:

| Thành phần | Tác động | Lý do | Mức chắc chắn |
|---|---|---|---|
| `PlaceOrder` | Trực tiếp | Tạo và gọi `AcmePayClient`, đọc vendor response | Đã thể hiện trong code |
| `AcmePayClient` | Trực tiếp | Implementation provider được thay | Đã thể hiện trong code |
| `ApplicationConfig` | Có thể trực tiếp | Có thể cần thay cấu hình/wiring nếu client được khởi tạo ở đây | Cần kiểm tra cấu hình thực tế |
| `PlaceOrderTest` | Có thể bắc cầu | Có thể tạo SDK client hoặc fixture theo vendor | Cần kiểm tra test |
| `OrderController` | Không nhất thiết | Nếu chỉ dùng `Receipt` nội bộ, không cần biết provider | Phụ thuộc contract hiện tại |
| `InvoiceReport` | Không nhất thiết | Không gọi payment client theo bối cảnh hiện tại | Không có cạnh được cung cấp |

Đừng đánh dấu mọi node là “bị ảnh hưởng” chỉ vì chúng nằm cùng module. Cần nêu đường dependency hoặc lý do cụ thể. Cũng đừng bỏ qua test, build configuration, secrets, monitoring và runbook nếu chúng chứa thông tin vendor.

## 8. Nhiệm vụ F — Đề xuất boundary giảm coupling

Với kịch bản đã chọn, đề xuất thay đổi nhỏ nhất có thể bảo vệ consumer khỏi implementation thay đổi. Mô tả:

1. Contract/port mới hoặc contract hiện có cần chỉnh gì?
2. Ai sở hữu contract: application, domain hay module tích hợp?
3. Implementation cụ thể nằm ở package nào?
4. Kiểu dữ liệu vendor nào cần được chuyển đổi ở adapter?
5. Dependency injection/composition root kết nối implementation ra sao?
6. Test nào chứng minh consumer không còn phụ thuộc implementation?
7. Những dependency nào vẫn cần giữ và vì sao?

Ví dụ cho kịch bản A:

```java
// Contract do application sở hữu.
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

// Adapter giữ chi tiết của nhà cung cấp.
final class AcmePayAdapter implements PaymentGateway {
    private final AcmePayClient client;

    AcmePayAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        VendorChargeResponse response = client.charge(
            new VendorChargeRequest(request.amount())
        );
        return PaymentResult.accepted(response.transactionId());
    }
}
```

Sau refactor, `PlaceOrder` nhận `PaymentGateway` qua constructor và chỉ dùng `PaymentRequest`/`PaymentResult` thuộc contract nội bộ. `ApplicationConfig` chọn `AcmePayAdapter` hoặc adapter mới. Khi thay provider, phần thay đổi tập trung ở adapter và wiring.

Không sao chép nguyên interface của SDK thành `PaymentGateway` rồi để vendor type trong chữ ký. Contract cần thể hiện capability của ứng dụng, không phải đổi tên dependency cũ.

## 9. Nhiệm vụ G — Vẽ đồ thị sau thay đổi

Vẽ lại compile-time graph và runtime graph sau refactor. Với kịch bản A, compile-time graph mong đợi có dạng:

```mermaid
flowchart TD
    Controller[OrderController] --> Place[PlaceOrder]
    Place --> Port[PaymentGateway port]
    Place --> Order[Order]
    Adapter[AcmePayAdapter] --> Port
    Adapter --> SDK[AcmePay SDK]
    Config[ApplicationConfig] --> Place
    Config --> Adapter
```

Quy ước mũi tên vẫn là “source phụ thuộc vào target”. Vì vậy `AcmePayAdapter --> PaymentGateway` biểu diễn implementation phụ thuộc vào abstraction. Runtime call lại đi từ `PlaceOrder` qua port tới `AcmePayAdapter`, rồi tới SDK.

So sánh hai đồ thị và ghi:

- Cạnh nào đã bị loại bỏ?
- Cạnh nào được thêm vào?
- Consumer nào không còn biết implementation cụ thể?
- Có node hoặc abstraction nào mới tạo thêm chi phí không?
- Nếu thay AcmePay bằng provider khác, node nào dự kiến phải thay?
- Runtime failure nào vẫn tồn tại dù compile-time coupling đã giảm?

## 10. Bài làm mẫu — Kịch bản thay payment provider

Phần này là một lời giải tham khảo để bạn so sánh với bài làm của mình. Hãy hoàn thành các nhiệm vụ A–G trước khi đọc phần này.

### Đồ thị trước refactor

```mermaid
flowchart TD
    Controller[OrderController] --> Place[PlaceOrder]
    Place --> Order[Order]
    Place --> Jdbc[JdbcOrderRepository]
    Place --> Acme[AcmePayClient]
    Place --> Tax[StandardTaxCalculator]
    Tax --> Rules[TaxRules]
    Report[InvoiceReport] --> Jdbc
    Jdbc --> DB[(Orders database)]
```

`PlaceOrder` có fan-out lớn và phụ thuộc trực tiếp vào ba implementation. `JdbcOrderRepository` có fan-in từ cả `PlaceOrder` và `InvoiceReport`; vì vậy thay persistence có phạm vi rộng hơn thay payment provider trong đồ thị hiện tại.

### Tác động khi thay payment

Trực tiếp: `PlaceOrder` và `AcmePayClient`. Có khả năng bị ảnh hưởng: cấu hình, test, secret, dashboard, alert và runbook liên quan provider. `InvoiceReport` không có dependency payment trong bối cảnh đã cho, nên không nên đưa nó vào impact list nếu chưa có bằng chứng.

### Đồ thị sau refactor

```mermaid
flowchart TD
    Controller[OrderController] --> Place[PlaceOrder]
    Place --> Order[Order]
    Place --> Port[PaymentGateway]
    Place --> Tax[StandardTaxCalculator]
    Adapter[AcmePayAdapter] --> Port
    Adapter --> Acme[AcmePay SDK]
    Config[ApplicationConfig] --> Adapter
    Config --> Place
    Report[InvoiceReport] --> Jdbc[JdbcOrderRepository]
    Place --> Jdbc
    Jdbc --> DB[(Orders database)]
```

Sau thay đổi, `PlaceOrder` không còn phụ thuộc compile-time vào `AcmePayClient` hoặc vendor DTO. `AcmePayAdapter` phụ thuộc vào port và SDK. Khi thay provider, tạo adapter khác triển khai cùng port và đổi wiring. `PlaceOrder` cùng unit test của nó không cần biết vendor.

### Kiểm chứng

- Unit test `PlaceOrder` dùng fake `PaymentGateway` để kiểm tra success, declined và unavailable.
- Contract test xác minh adapter ánh xạ amount, transaction reference và lỗi đúng semantics.
- Integration test chạy với sandbox/stub server của provider để kiểm tra protocol thực tế.
- Architecture test cấm `application..` phụ thuộc `com.acme.pay.sdk..`.
- Một thay đổi provider thử nghiệm chỉ cần sửa adapter và composition root; số package consumer phải sửa giảm.

### Trade-off còn lại

- Adapter cần mapping và contract test.
- Lỗi timeout sau khi provider đã nhận giao dịch vẫn cần idempotency/reconciliation.
- Cấu hình credential, webhook và monitoring vẫn cần thay theo provider.
- Contract `PaymentGateway` phải đủ diễn đạt outcome chưa xác định, không chỉ accepted/declined.

Điểm quan trọng là compile-time coupling giảm, nhưng mọi chi phí tích hợp không biến mất. Hãy phân biệt những gì boundary đã cách ly với những gì vẫn thuộc trách nhiệm vận hành.

## 11. Bài làm tham khảo — Nếu chọn thay persistence

Nếu chọn kịch bản B, impact graph cho thấy `PlaceOrder` và `InvoiceReport` cùng phụ thuộc `JdbcOrderRepository`. Cần xác định hai consumer có cùng nhu cầu repository hay đang dùng các truy vấn khác nhau.

Một port có thể được đặt theo capability:

```java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

Nhưng `InvoiceReport` có thể cần truy vấn báo cáo theo khoảng ngày, tổng tiền hoặc phân trang. Không nên nhồi mọi query vào một interface tổng quát. Có thể tách `OrderRepository` cho use case và `InvoiceReadModel`/`InvoiceReportQuery` cho reporting nếu các nhu cầu và cách tối ưu khác nhau.

Sau refactor, adapter JDBC hoặc document database triển khai các port phù hợp. Cần kiểm tra semantics transaction, consistency, ordering và pagination; đổi công nghệ lưu trữ không chỉ là thay class.

## 12. Bài làm tham khảo — Nếu chọn thay chính sách thuế

Nếu chọn kịch bản C, hãy xác định `StandardTaxCalculator` có phải một chi tiết biến động hay là quy tắc domain ổn định. Nếu có nhiều policy theo vùng hoặc loại khách hàng, một strategy có thể phù hợp:

```java
public interface TaxPolicy {
    TaxResult calculate(TaxContext context);
}
```

`PlaceOrder` hoặc một domain service dùng `TaxPolicy`, còn composition root chọn policy phù hợp. Contract cần thể hiện currency, rounding, exemption, jurisdiction và ngày hiệu lực. Nếu chỉ có một công thức đơn giản và không có biến thể dự kiến, class trực tiếp có thể đủ.

Đừng tạo strategy chỉ vì đề bài nhắc tới interface. Hãy chứng minh có nhiều quy tắc hợp lệ hoặc một boundary thay đổi độc lập.

## 13. Nhiệm vụ H — Kiểm tra giả thuyết bằng test

Với kịch bản bạn chọn, xác định test nào có thể chứng minh tác động đã giảm:

| Loại kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Unit test | Consumer có chạy mà không khởi tạo implementation cụ thể không? |
| Contract test | Các implementation có tuân thủ cùng semantics không? |
| Adapter integration test | Mapping/protocol với dependency thật có đúng không? |
| Architecture test | Consumer có còn import implementation bị cấm không? |
| Build/module test | Dependency giữa module có đi đúng hướng không? |
| Change simulation | Thay implementation có buộc sửa consumer không? |

Không cần viết toàn bộ test code trong bài nộp nếu bài tập chỉ yêu cầu thiết kế. Nhưng phải ghi tên test, boundary được kiểm tra và kết quả mong đợi. Nếu có code mẫu, nêu rõ đó là unit, contract hay integration test.

## 14. Nhiệm vụ I — Ghi trade-off và residual risk

Mọi refactor đều có chi phí. Hãy ghi tối thiểu:

- Lợi ích: cạnh dependency nào bị loại bỏ, consumer nào được cách ly?
- Chi phí mới: interface, adapter, mapper, wiring hoặc test nào cần duy trì?
- Rủi ro: contract có thể thiếu semantics gì? Mapping có thể làm mất dữ liệu nào?
- Runtime: timeout, retry, consistency hoặc side effect nào vẫn còn?
- Ownership: team nào sở hữu port, adapter và thay đổi contract?
- Rollback: có thể quay lại implementation cũ hoặc giữ compatibility trong rollout không?

Một đề xuất tốt không tuyên bố “đã loại bỏ coupling”. Nó nêu rõ coupling nào giảm, coupling nào còn và vì sao trade-off được chấp nhận.

## 15. Mẫu phiếu nộp bài

Bạn có thể dùng mẫu sau để trình bày kết quả:

```text
1. Kịch bản thay đổi đã chọn:
2. Lý do chọn (tần suất/phạm vi/chi phí/rủi ro):
3. Node trong compile-time graph:
4. Các cạnh compile-time chính:
5. Luồng runtime cho kịch bản:
6. Tác động trực tiếp:
7. Tác động bắc cầu:
8. Giả định cần xác minh:
9. Boundary/contract đề xuất:
10. Đồ thị sau thay đổi:
11. Test dùng để xác minh:
12. Trade-off và residual risk:
13. Tiêu chí thành công có thể đo:
```

Đồ thị có thể được đính kèm dưới dạng Mermaid hoặc ảnh. Nếu dùng Mermaid, giữ node name nhất quán giữa đồ thị trước và sau để reviewer dễ đối chiếu.

## 16. Tiêu chí đánh giá bài làm

| Tiêu chí | Đạt yêu cầu khi |
|---|---|
| Độ chính xác của node/cạnh | Cạnh có bằng chứng từ code hoặc được đánh dấu rõ là giả định |
| Phân biệt compile-time/runtime | Hai đồ thị không bị trộn lẫn; hướng mũi tên được giải thích |
| Chọn kịch bản | Có lý do dựa trên volatility, impact, cost hoặc risk |
| Impact analysis | Phân biệt trực tiếp/bắc cầu và không đưa node vào tùy tiện |
| Đề xuất boundary | Contract thuộc owner phù hợp và không lộ chi tiết implementation không cần thiết |
| Trade-off | Ghi cả lợi ích, chi phí mới và residual risk |
| Verification | Có test/metric cụ thể chứng minh thay đổi đạt mục tiêu |

Một bài làm không cần chọn cùng kịch bản với lời giải mẫu. Kịch bản khác vẫn đạt nếu đồ thị đúng, đường tác động được giải thích và đề xuất xử lý đúng nguyên nhân coupling.

## 17. Những lỗi thường gặp khi làm bài

| Lỗi | Vì sao chưa đúng | Cách sửa |
|---|---|---|
| Vẽ mọi dependency thành một loại mũi tên | Không phân biệt code biết kiểu nào với runtime gọi ai | Tách compile-time graph và runtime call graph |
| Đánh dấu mọi class cùng package là bị ảnh hưởng | Không có đường dependency hoặc lý do thay đổi | Truy vết cạnh trực tiếp/bắc cầu và nêu bằng chứng |
| Chỉ xem code production, bỏ qua test/config | Thay implementation có thể làm wiring/test/secret hỏng | Bổ sung test, build, config và vận hành vào impact list |
| Tạo interface cho mọi class | Tăng indirection mà không bảo vệ boundary | Chỉ tạo port cho capability có consumer và lý do thay đổi rõ |
| Chỉ đếm số import | Không phản ánh semantics, runtime hoặc deployment coupling | Kết hợp volatility, ownership, co-change và risk |
| Cho rằng đổi repository chỉ là đổi class | Schema, transaction và consistency cũng thay đổi | Kiểm tra contract dữ liệu và integration behavior |
| Kết luận adapter đã loại bỏ mọi coupling | Side effect, credential và protocol vẫn còn | Ghi residual risk và test tương ứng |

## 18. Mở rộng — Phân tích kịch bản thay đổi theo hai chiều

Sau khi hoàn thành một kịch bản, thử một thay đổi thứ hai chỉ để so sánh trên giấy:

- Một thay đổi implementation nhưng contract giữ nguyên.
- Một thay đổi semantics buộc contract phải tiến hóa.

Ví dụ với payment:

- Thay AcmePay SDK bằng SDK khác nhưng vẫn hỗ trợ cùng `PaymentGateway`: chủ yếu thay adapter và wiring.
- Thêm trạng thái `OutcomeUnknown` vì timeout có thể xảy ra sau khi provider nhận giao dịch: contract và consumer cần được xem xét vì semantics thay đổi.

So sánh này giúp phân biệt thay đổi implementation mà boundary nên che giấu với thay đổi hợp đồng mà consumer cần biết. Loose coupling không có nghĩa consumer không bao giờ phải thay đổi; nó giúp thay đổi chỉ lan tới những bên thực sự phụ thuộc vào semantics mới.

## 19. Tự đánh giá sau bài thực hành

Trả lời bằng một hoặc hai câu cho mỗi câu hỏi:

1. Cạnh nào trong đồ thị hiện trạng tạo coupling lớn nhất cho kịch bản bạn chọn?
2. Có cạnh nào bạn nghĩ cần loại bỏ nhưng thực tế là dependency nghiệp vụ hợp lý không?
3. Contract mới có được đặt ở phía có nhu cầu và quyền sở hữu phù hợp không?
4. Có thêm lớp nào chỉ chuyển tiếp method mà không giảm kiến thức consumer phải có không?
5. Thay đổi implementation có thể được kiểm thử mà không gọi hệ thống ngoài không?
6. Semantics nào vẫn phải được consumer biết và vì sao?
7. Bạn sẽ đo điều gì sau khi refactor để chứng minh impact scope đã giảm?

Nếu không thể trả lời câu 7 bằng một chỉ số hoặc test cụ thể, hãy bổ sung tiêu chí thành công trước khi xem đề xuất là hoàn tất.

## Ghi nhớ

Hãy vẽ riêng compile-time dependency graph và runtime call graph, ghi rõ hướng mũi tên, node và giả định. Dùng đồ thị để truy vết consumer trực tiếp/bắc cầu, shared resource và các thành phần có thể phải sửa khi một implementation thay đổi. Chọn một kịch bản dựa trên tần suất, phạm vi ảnh hưởng, chi phí và rủi ro; không đưa mọi node vào impact list nếu không có đường phụ thuộc hoặc lý do cụ thể. Đề xuất boundary theo capability và ownership, rồi vẽ lại đồ thị để chỉ ra cạnh được loại bỏ và cạnh mới được thêm. Xác minh bằng unit, contract, integration và architecture tests phù hợp. Cuối cùng, ghi cả lợi ích, chi phí indirection, runtime risk và semantics vẫn phải được chia sẻ. Đồ thị là công cụ hỗ trợ quyết định; chất lượng nằm ở cách bạn giải thích bằng chứng và chọn một thay đổi có phạm vi rõ ràng.
