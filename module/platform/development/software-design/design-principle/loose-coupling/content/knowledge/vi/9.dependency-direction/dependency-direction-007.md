# Cô lập phụ thuộc bên ngoài tại biên ứng dụng

Một ứng dụng thường phải giao tiếp với cơ sở dữ liệu, cổng thanh toán, dịch vụ email, hệ thống định danh, message broker hoặc API của đối tác. Những hệ thống này cần thiết để ứng dụng hoạt động, nhưng cách chúng triển khai có thể thay đổi: nhà cung cấp đổi SDK, giao thức thay đổi, cơ sở dữ liệu được thay thế hoặc dịch vụ bên ngoài gặp lỗi.

Nếu logic nghiệp vụ gọi trực tiếp thư viện hoặc API của các hệ thống đó, phụ thuộc kỹ thuật sẽ lan sâu vào ứng dụng. Nhiều lớp phải biết cấu trúc request, response, exception và cấu hình riêng của nhà cung cấp. Khi thay đổi một tích hợp, nhóm phát triển phải sửa và kiểm thử lại nhiều nơi.

**Cô lập phụ thuộc bên ngoài tại biên ứng dụng** là cách tổ chức trong đó phần lõi nghiệp vụ mô tả nhu cầu cộng tác qua các hợp đồng do ứng dụng sở hữu; các adapter ở biên chịu trách nhiệm chuyển đổi hợp đồng đó sang cách giao tiếp cụ thể với hệ thống bên ngoài. Nhờ vậy, logic nghiệp vụ tập trung vào quy tắc của ứng dụng, còn chi tiết tích hợp được giới hạn tại nơi dữ liệu và quyền điều khiển đi qua ranh giới.

Cách làm này hỗ trợ Dependency Inversion, Dependency Injection và thiết kế liên kết lỏng: phần lõi không phụ thuộc trực tiếp vào SDK hoặc giao thức bên ngoài, và một adapter có thể được thay thế mà không làm thay đổi hành vi nghiệp vụ đã cam kết.

## 1. Biên ứng dụng nằm ở đâu?

Biên ứng dụng là nơi luồng điều khiển hoặc dữ liệu đi vào hay đi ra khỏi phần lõi. Một số ví dụ:

- Request HTTP đi từ trình duyệt vào ứng dụng.
- Lệnh từ dòng lệnh hoặc tác vụ nền kích hoạt một use case.
- Ứng dụng đọc hoặc ghi dữ liệu qua cơ sở dữ liệu.
- Ứng dụng yêu cầu một nhà cung cấp thanh toán xử lý giao dịch.
- Ứng dụng gửi sự kiện qua message broker.
- Ứng dụng lấy thời gian hiện tại, gửi email hoặc ghi tệp.

Có thể chia thành hai hướng:

- **Phụ thuộc đi vào ứng dụng:** controller HTTP, giao diện dòng lệnh, consumer message hoặc scheduler gọi một use case của ứng dụng.
- **Phụ thuộc đi ra khỏi ứng dụng:** use case cần lưu dữ liệu, gửi sự kiện hoặc gọi một dịch vụ bên ngoài.

Một thành phần ở biên chuyển đổi giao thức hoặc mô hình dữ liệu bên ngoài thành kiểu dữ liệu mà phần lõi hiểu. Phần lõi không cần biết request đến từ HTTP hay message queue, cũng không cần biết dữ liệu được lưu bằng PostgreSQL hay một dịch vụ khác.

```mermaid
flowchart LR
    subgraph Inbound["Adapter đi vào"]
        HTTP[HTTP Controller]
        MSG[Message Consumer]
        CLI[CLI / Scheduler]
    end

    subgraph Core["Phần lõi ứng dụng"]
        UC[Use Case]
        PORTS[Ports / Hợp đồng]
        UC --- PORTS
    end

    subgraph Outbound["Adapter đi ra"]
        DB[Database Adapter]
        PAY[Payment Adapter]
        EVT[Event Publisher]
    end

    HTTP --> UC
    MSG --> UC
    CLI --> UC
    UC --> PORTS
    PORTS -. được triển khai bởi .-> DB
    PORTS -. được triển khai bởi .-> PAY
    PORTS -. được triển khai bởi .-> EVT
```

Sơ đồ thể hiện hướng cộng tác lúc chạy và hướng phụ thuộc trong mã nguồn. Adapter gọi vào phần lõi qua hợp đồng của use case; adapter đi ra triển khai các port mà phần lõi cần. Các thư viện và giao thức cụ thể nằm ở phía adapter.

## 2. Đặt hợp đồng tại nơi sở hữu nhu cầu

Một sai lầm thường gặp là lấy API của nhà cung cấp làm interface nội bộ. Ví dụ, ứng dụng có thể tạo interface giống hệt SDK thanh toán với hàng chục tham số, kiểu dữ liệu và exception riêng của nhà cung cấp. Khi đó, phần lõi vẫn bị ràng buộc vào mô hình bên ngoài dù đã có interface.

Hợp đồng nên được thiết kế theo **nhu cầu của ứng dụng**. Nếu use case chỉ cần yêu cầu thu tiền và biết kết quả, port có thể diễn đạt đúng hai việc đó:

```java
record ChargeRequest(
        OrderId orderId,
        Money amount,
        String idempotencyKey) {
}

sealed interface ChargeResult {
    record Approved(PaymentReference reference)
            implements ChargeResult {}

    record Declined(PaymentDeclineReason reason)
            implements ChargeResult {}

    record TemporarilyUnavailable()
            implements ChargeResult {}

    record OutcomeUnknown()
            implements ChargeResult {}
}

interface PaymentPort {
    ChargeResult charge(ChargeRequest request);
}
```

Các kiểu `Money`, `OrderId`, `PaymentReference` và `PaymentDeclineReason` thuộc mô hình của ứng dụng. Chúng diễn tả ý nghĩa nghiệp vụ, không phải kiểu request/response của SDK.

Port này không cần biết nhà cung cấp dùng REST, gRPC hay một thư viện Java. Nó cũng không buộc use case xử lý exception đặc thù như `AcmeTimeoutException` hoặc `AcmeCardDeclinedException`. Adapter sẽ chuyển đổi các chi tiết đó sang kết quả đã định nghĩa.

Một hợp đồng tốt cần đủ nhỏ để mô tả nhu cầu thực tế, nhưng vẫn đầy đủ về đầu vào, đầu ra, lỗi, thời gian chờ và các cam kết quan sát được. Không nên tạo interface chỉ để sao chép mọi phương thức của một SDK.

## 3. Adapter cô lập SDK và giao thức bên ngoài

Adapter là thành phần triển khai port và chịu trách nhiệm giao tiếp với hệ thống cụ thể. Adapter thường đảm nhiệm:

- Tạo request theo định dạng của nhà cung cấp.
- Chuyển kiểu dữ liệu nội bộ sang kiểu dữ liệu bên ngoài.
- Gọi SDK hoặc HTTP client.
- Ánh xạ response thành kết quả nghiệp vụ.
- Chuyển exception kỹ thuật thành lỗi hoặc kết quả mà hợp đồng công khai định nghĩa.
- Áp dụng timeout, xác thực, giới hạn retry và ghi nhận telemetry phù hợp.

Ví dụ, một adapter thanh toán sử dụng SDK của nhà cung cấp:

```java
class AcmePaymentAdapter implements PaymentPort {
    private final AcmePaymentClient client;

    AcmePaymentAdapter(AcmePaymentClient client) {
        this.client = client;
    }

    @Override
    public ChargeResult charge(ChargeRequest request) {
        AcmeChargeCommand command = new AcmeChargeCommand(
                request.orderId().value(),
                request.amount().minorUnits(),
                request.amount().currencyCode(),
                request.idempotencyKey());

        try {
            AcmeChargeResponse response = client.charge(command);

            if (response.approved()) {
                return new ChargeResult.Approved(
                        new PaymentReference(response.paymentId()));
            }

            return new ChargeResult.Declined(
                    mapDeclineReason(response.declineCode()));

        } catch (AcmeTimeoutException ex) {
            return new ChargeResult.OutcomeUnknown();

        } catch (AcmeConnectionException ex) {
            // Chỉ dùng kết quả này nếu biết request chưa được gửi đi.
            return new ChargeResult.TemporarilyUnavailable();
        }
    }

    private PaymentDeclineReason mapDeclineReason(String code) {
        return switch (code) {
            case "INSUFFICIENT_FUNDS" ->
                    PaymentDeclineReason.INSUFFICIENT_FUNDS;
            case "CARD_EXPIRED" ->
                    PaymentDeclineReason.PAYMENT_METHOD_EXPIRED;
            default ->
                    PaymentDeclineReason.OTHER_DECLINE;
        };
    }
}
```

Đây là ví dụ minh họa; tên lớp và exception thuộc SDK giả định. Điểm quan trọng là các kiểu `Acme*` chỉ xuất hiện trong adapter. `PaymentPort` và use case không phải import chúng.

Nếu nhà cung cấp đổi SDK hoặc mã từ chối, adapter có thể được cập nhật để tiếp tục đáp ứng hợp đồng. Nếu ứng dụng chuyển sang nhà cung cấp khác, có thể tạo adapter mới triển khai cùng `PaymentPort`.

Không nên để adapter trả nguyên response của SDK hoặc ném exception riêng của nhà cung cấp xuyên qua ranh giới. Việc đó sẽ làm rò rỉ chi tiết tích hợp và khiến các thành phần khác phải biết cách xử lý chúng.

## 4. Phần lõi gọi port thay vì gọi trực tiếp hệ thống bên ngoài

Use case điều phối quy trình nghiệp vụ và chỉ phụ thuộc vào các hợp đồng mà nó cần. Ví dụ:

```java
interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}

class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;

    PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    @Override
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);

        ChargeRequest request = new ChargeRequest(
                order.id(),
                order.total(),
                command.idempotencyKey());

        ChargeResult result = payments.charge(request);

        if (result instanceof ChargeResult.Approved approved) {
            order.markPaid(approved.reference());
            orders.save(order);
            return PlaceOrderResult.accepted(order.id());
        }

        if (result instanceof ChargeResult.Declined declined) {
            order.markPaymentDeclined(declined.reason());
            orders.save(order);
            return PlaceOrderResult.paymentDeclined(order.id());
        }

        return PlaceOrderResult.paymentPending(order.id());
    }
}
```

Use case biết quy trình đặt hàng và ý nghĩa của kết quả thanh toán. Nó không biết endpoint, JSON, token xác thực hoặc cách SDK tạo request. Nếu một nhà cung cấp trả mã lỗi khác, adapter chuyển mã đó thành `PaymentDeclineReason` tương ứng.

Đoạn code rút gọn nhằm minh họa hướng phụ thuộc. Ứng dụng thực tế cần xác định rõ ranh giới giao dịch, cách xử lý kết quả không xác định sau timeout và cách đối soát giao dịch. Không nên coi timeout là bằng chứng chắc chắn rằng thanh toán thất bại: nhà cung cấp có thể đã xử lý giao dịch nhưng response bị mất. Idempotency key và quy trình truy vấn trạng thái giúp tránh thu tiền hai lần.

## 5. Dependency Inversion định hướng phụ thuộc về phần lõi

Dependency Inversion Principle (DIP) yêu cầu các chính sách cấp cao không phụ thuộc trực tiếp vào chi tiết cấp thấp. Cả hai nên phụ thuộc vào abstraction phù hợp; abstraction không nên bị chi phối bởi chi tiết của implementation.

Khi cô lập tích hợp:

- Use case là chính sách nghiệp vụ cấp cao.
- `PaymentPort` là abstraction mô tả nhu cầu thanh toán của ứng dụng.
- `AcmePaymentAdapter` là chi tiết kỹ thuật triển khai abstraction đó.
- Adapter tham chiếu đến port và kiểu nghiệp vụ; phần lõi không tham chiếu ngược đến SDK.

Hướng phụ thuộc trong mã nguồn:

```mermaid
flowchart BT
    PORT[PaymentPort - abstraction của ứng dụng]
    CORE[PlaceOrderService - chính sách nghiệp vụ]
    ADAPTER[AcmePaymentAdapter - chi tiết tích hợp]
    SDK[Acme SDK / HTTP API]

    CORE --> PORT
    ADAPTER -. implements .-> PORT
    ADAPTER --> SDK
```

Lúc chạy, use case gọi phương thức trên đối tượng adapter được tiêm vào. Nhưng trong mã nguồn, adapter phụ thuộc vào abstraction của ứng dụng. Sự đảo chiều này giúp phần lõi không bị ràng buộc vào nhà cung cấp.

Không phải mọi lớp đều cần interface. Hãy tạo port tại ranh giới nơi có nhu cầu thay thế, kiểm thử độc lập hoặc cô lập một quyết định kỹ thuật có khả năng thay đổi. Một abstraction không có ý nghĩa hoặc chỉ sao chép SDK có thể làm thiết kế phức tạp hơn mà không giảm phụ thuộc thực sự.

## 6. Dependency Injection và Composition Root

Sau khi định nghĩa port và adapter, ứng dụng cần kết nối chúng khi khởi động. **Dependency Injection** cung cấp implementation cho thành phần cần sử dụng. **Composition Root** là nơi tập trung cấu hình và lắp ghép các đối tượng của ứng dụng.

Ví dụ đơn giản:

```java
class ApplicationConfiguration {
    PlaceOrderService placeOrderService(
            DataSource dataSource,
            AcmePaymentClient paymentClient) {

        OrderRepository orderRepository =
                new SqlOrderRepository(dataSource);

        PaymentPort paymentPort =
                new AcmePaymentAdapter(paymentClient);

        return new PlaceOrderService(
                orderRepository,
                paymentPort);
    }
}
```

Trong ứng dụng dùng framework DI, việc lắp ghép có thể được thực hiện bằng cấu hình hoặc annotation. Nguyên tắc vẫn giống nhau: use case nhận phụ thuộc qua constructor, còn cấu hình khởi động quyết định adapter cụ thể nào được sử dụng.

Lợi ích của cách tổ chức này:

- Thay adapter không buộc sửa logic nghiệp vụ.
- Unit test có thể tiêm fake hoặc stub.
- Môi trường phát triển có thể dùng adapter giả lập, còn môi trường thật dùng adapter kết nối dịch vụ thực.
- Cấu hình, credentials và endpoint được giữ tại lớp tích hợp hoặc cấu hình ứng dụng.
- Các phụ thuộc được nhìn thấy rõ trong constructor, giúp kiểm tra và hiểu thành phần dễ hơn.

Tránh để use case tự tạo `new AcmePaymentClient(...)`, đọc biến môi trường hoặc tự tìm service locator. Những cách đó giấu phụ thuộc và kéo chi tiết hạ tầng vào phần lõi.

## 7. Cô lập cả phụ thuộc đi vào ứng dụng

Các adapter đi vào cũng cần chuyển đổi dữ liệu bên ngoài sang mô hình của ứng dụng. Ví dụ, controller HTTP nhận JSON và gọi use case:

```java
record PlaceOrderHttpRequest(
        String customerId,
        List<OrderLineHttpRequest> lines) {
}

class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    HttpResponse create(PlaceOrderHttpRequest request) {
        PlaceOrderCommand command = new PlaceOrderCommand(
                new CustomerId(request.customerId()),
                request.lines().stream()
                        .map(line -> new OrderLineCommand(
                                new ProductId(line.sku()),
                                line.quantity()))
                        .toList());

        PlaceOrderResult result = placeOrder.execute(command);
        return toHttpResponse(result);
    }
}
```

Controller là adapter đầu vào. Nó chịu trách nhiệm hiểu HTTP, JSON, header và mã phản hồi. Use case không cần biết `HttpRequest`, `HttpResponse` hoặc annotation của framework web.

Có thể có nhiều adapter đầu vào cho cùng một use case: HTTP controller, consumer message, CLI hoặc scheduler. Tất cả gọi cùng một hợp đồng ứng dụng nhưng chuyển đổi dữ liệu theo giao thức riêng.

Điều này giúp quy tắc nghiệp vụ được tái sử dụng và tránh việc một use case bị gắn chặt với cách người dùng hoặc hệ thống khác gọi nó.

## 8. Chuyển đổi mô hình tại ranh giới

Một tích hợp bên ngoài thường có mô hình dữ liệu riêng. Không nên đưa trực tiếp các DTO của đối tác vào phần lõi, vì những thay đổi trong API đối tác sẽ lan sang logic nghiệp vụ.

Adapter có thể đóng vai trò **Anti-Corruption Layer**: chuyển đổi mô hình bên ngoài sang mô hình có ý nghĩa trong ứng dụng và ngăn khái niệm của hệ thống ngoài làm biến dạng mô hình nội bộ.

Ví dụ, nhà cung cấp thanh toán dùng mã:

```text
00 = Approved
05 = Do not honor
51 = Insufficient funds
54 = Expired card
```

Ứng dụng có thể định nghĩa:

```java
enum PaymentDeclineReason {
    INSUFFICIENT_FUNDS,
    PAYMENT_METHOD_EXPIRED,
    OTHER_DECLINE
}
```

Adapter chuyển mã nhà cung cấp sang enum nội bộ. Use case không cần biết mã `51` hoặc `54`, và nếu nhà cung cấp khác dùng mã hoàn toàn khác, chỉ adapter cần thay đổi.

Quy tắc ánh xạ nên được kiểm thử vì nó là nơi hai mô hình gặp nhau. Nếu có mã chưa biết, adapter cần xử lý theo chính sách đã công bố: giữ mã gốc để chẩn đoán an toàn, ánh xạ sang trường hợp dự phòng hoặc trả kết quả không hỗ trợ. Không nên đoán rằng một mã lạ có nghĩa là thành công hay thất bại cụ thể.

## 9. Xử lý lỗi và độ tin cậy tại biên

Phụ thuộc bên ngoài có thể chậm, ngắt kết nối, giới hạn lưu lượng hoặc trả dữ liệu không hợp lệ. Adapter là nơi phù hợp để chuyển các lỗi giao thức và lỗi thư viện thành kết quả mà phần lõi có thể hiểu.

Cần phân biệt:

- **Lỗi nghiệp vụ:** yêu cầu bị từ chối theo quy tắc, chẳng hạn thanh toán không được chấp nhận.
- **Lỗi tạm thời:** timeout, mất kết nối hoặc dịch vụ đang quá tải.
- **Lỗi cấu hình hoặc xác thực:** credentials sai, endpoint không hợp lệ hoặc quyền truy cập bị từ chối.
- **Lỗi dữ liệu/hợp đồng:** response thiếu trường bắt buộc, sai định dạng hoặc có giá trị không thể diễn giải.

Một số chính sách thường được áp dụng tại adapter hoặc lớp tích hợp:

- **Timeout:** giới hạn thời gian chờ để request không giữ tài nguyên vô hạn.
- **Retry có điều kiện:** chỉ thử lại khi thao tác an toàn hoặc có idempotency key.
- **Circuit breaker:** tạm ngừng gọi dịch vụ đang lỗi liên tục để tránh làm tình trạng xấu hơn.
- **Bulkhead / concurrency limit:** giới hạn số request đồng thời để lỗi của một tích hợp không chiếm hết tài nguyên.
- **Telemetry:** ghi nhận latency, timeout, mã kết quả và correlation ID để điều tra.

Không nên biến mọi lỗi thành một kết quả chung như `FAILED` nếu use case cần phân biệt từ chối nghiệp vụ và lỗi tạm thời. Hợp đồng nên đủ rõ để use case quyết định có thể thử lại, chờ xử lý hoặc thông báo thất bại.

Cũng không nên để adapter che giấu mọi lỗi bằng cách trả dữ liệu giả hoặc mặc định thành công. Cách xử lý lỗi phải phù hợp với cam kết nghiệp vụ và được quan sát trong log/metrics mà không làm lộ bí mật hoặc dữ liệu nhạy cảm.

## 10. Kiểm thử phần lõi và adapter độc lập

Cô lập phụ thuộc tạo điều kiện kiểm thử từng phần qua hợp đồng.

### Unit test cho use case

Tiêm fake port để kiểm tra quy tắc nghiệp vụ mà không gọi nhà cung cấp thật:

```java
class FakePaymentPort implements PaymentPort {
    private ChargeResult nextResult;

    void returnNext(ChargeResult result) {
        this.nextResult = result;
    }

    @Override
    public ChargeResult charge(ChargeRequest request) {
        return nextResult;
    }
}

@Test
void approvedPaymentMarksOrderAsPaid() {
    FakePaymentPort payments = new FakePaymentPort();
    payments.returnNext(
            new ChargeResult.Approved(
                    new PaymentReference("PAY-1001")));

    InMemoryOrderRepository orders =
            new InMemoryOrderRepository();

    PlaceOrderService service =
            new PlaceOrderService(orders, payments);

    PlaceOrderResult result = service.execute(sampleCommand());

    assertTrue(result.accepted());
    assertEquals(
            OrderStatus.PAID,
            orders.lastSaved().status());
}
```

Unit test có thể kiểm tra thêm trường hợp từ chối, timeout hoặc kết quả chưa xác định. Mục tiêu là xác minh use case xử lý đúng hợp đồng, không cần biết SDK thực hiện HTTP thế nào.

### Contract test cho adapter

Contract test xác minh adapter tuân thủ port:

- Request nội bộ được ánh xạ sang request của nhà cung cấp đúng đơn vị và mã định danh.
- Response thành công được ánh xạ sang `Approved`.
- Mã từ chối được ánh xạ sang lý do nghiệp vụ đúng.
- Timeout được chuyển thành `OutcomeUnknown`; lỗi kết nối chỉ được xem là tạm thời khi adapter xác định request chưa được gửi đi.
- Mã chưa biết được xử lý theo chính sách đã định nghĩa.
- Idempotency key được truyền chính xác khi nhà cung cấp hỗ trợ.

Có thể chạy contract test với mock server hoặc sandbox của nhà cung cấp. Các test này tập trung vào hành vi quan sát được của adapter.

### Integration test

Integration test kiểm tra việc ghép nối với hệ thống thật hoặc môi trường tương thích: kết nối database, serialize, xác thực, cấu hình timeout và giao tiếp mạng. Không cần mọi unit test phải khởi động toàn bộ hạ tầng.

## 11. Khi nào cần một adapter riêng?

Một adapter riêng thường hữu ích khi:

- Ứng dụng gọi dịch vụ hoặc thư viện của bên thứ ba.
- Có khả năng thay nhà cung cấp hoặc giao thức.
- Cần bảo vệ phần lõi khỏi kiểu dữ liệu và exception bên ngoài.
- Cần mô phỏng phụ thuộc trong unit test.
- Nhiều use case dùng chung một tích hợp và cần thống nhất chính sách.
- Cần kiểm soát retry, timeout, xác thực hoặc mapping tại một nơi.

Không phải mọi lời gọi hàm đều cần adapter. Một tiện ích thuần, ổn định và không tạo ranh giới kỹ thuật đáng kể có thể được dùng trực tiếp. Tách lớp chỉ có ích khi nó cô lập một quyết định có khả năng thay đổi hoặc làm rõ trách nhiệm cộng tác.

Một adapter quá mỏng chỉ chuyển tiếp từng tham số nhưng không che giấu kiểu dữ liệu, lỗi hoặc giao thức bên ngoài có thể không tạo ra lợi ích. Hãy thiết kế port theo nhu cầu của ứng dụng và để adapter thực sự chuyển đổi qua ranh giới.

## 12. Những sai lầm thường gặp

- **Use case gọi SDK trực tiếp:** logic nghiệp vụ phụ thuộc vào kiểu dữ liệu, exception và cách cấu hình của nhà cung cấp.
- **Port sao chép API bên ngoài:** interface nội bộ vẫn bị chi phối bởi mô hình và thay đổi của đối tác.
- **Trả DTO bên ngoài qua phần lõi:** mọi thành phần phải biết cấu trúc response của nhà cung cấp.
- **Để controller chứa quy tắc nghiệp vụ:** logic bị gắn với HTTP và khó tái sử dụng từ message hoặc CLI.
- **Tạo adapter nhưng không ánh xạ lỗi:** exception kỹ thuật vẫn lan qua ranh giới.
- **Tự khởi tạo phụ thuộc trong use case:** dependency injection bị vô hiệu hóa và unit test khó cô lập.
- **Retry mọi request:** thao tác không idempotent có thể bị thực hiện nhiều lần, gây thu tiền hoặc tạo dữ liệu trùng.
- **Chia nhỏ abstraction quá mức:** nhiều interface không có ranh giới ý nghĩa khiến luồng cộng tác khó theo dõi.
- **Không kiểm thử adapter:** unit test của phần lõi đạt nhưng tích hợp thực tế có thể sai đơn vị, sai mã hoặc sai giao thức.

## 13. Quy trình cô lập một phụ thuộc bên ngoài

Khi tích hợp một dịch vụ mới hoặc refactor một lời gọi trực tiếp đang nằm trong logic nghiệp vụ, có thể thực hiện:

1. **Xác định nhu cầu nghiệp vụ:** use case cần thực hiện điều gì và cần thông tin nào từ hệ thống ngoài?
2. **Định nghĩa port:** tạo hợp đồng nhỏ bằng kiểu dữ liệu thuộc mô hình ứng dụng; quy định kết quả và lỗi.
3. **Tạo adapter:** đặt SDK, HTTP client, DTO bên ngoài, authentication và mapping trong adapter.
4. **Đảo chiều phụ thuộc:** để use case tham chiếu port; adapter triển khai port.
5. **Tiêm phụ thuộc tại composition root:** cung cấp implementation phù hợp qua constructor hoặc container DI.
6. **Định nghĩa độ tin cậy:** timeout, retry, idempotency, circuit breaker và chính sách lỗi theo yêu cầu nghiệp vụ.
7. **Kiểm thử theo ranh giới:** unit test phần lõi bằng fake, contract test adapter và integration test phần giao tiếp thật.
8. **Theo dõi sau triển khai:** quan sát lỗi, latency, retry và các mã kết quả để phát hiện thay đổi ở nhà cung cấp.

## 14. Checklist đánh giá ranh giới tích hợp

- [ ] Phần lõi chỉ phụ thuộc vào hợp đồng phản ánh nhu cầu của ứng dụng.
- [ ] SDK, HTTP client và DTO của nhà cung cấp chỉ xuất hiện ở adapter.
- [ ] Kiểu dữ liệu bên ngoài được ánh xạ sang mô hình nội bộ tại ranh giới.
- [ ] Exception và mã lỗi bên ngoài không rò rỉ qua hợp đồng công khai.
- [ ] Adapter được cung cấp qua Dependency Injection tại composition root.
- [ ] Use case không tự khởi tạo hoặc tự tìm dịch vụ hạ tầng.
- [ ] Timeout, retry và idempotency được xác định theo loại thao tác.
- [ ] Có chính sách cho lỗi tạm thời, lỗi nghiệp vụ và response không hợp lệ.
- [ ] Unit test phần lõi có thể chạy bằng fake hoặc stub.
- [ ] Adapter có contract test và tích hợp được kiểm tra ở phạm vi phù hợp.
- [ ] Có telemetry đủ để theo dõi tình trạng tích hợp mà không lộ dữ liệu nhạy cảm.

Cô lập phụ thuộc bên ngoài tại biên ứng dụng giúp phần lõi giữ được quyền kiểm soát đối với mô hình và quy tắc nghiệp vụ. Các hệ thống bên ngoài được truy cập qua port có ý nghĩa, còn adapter chịu trách nhiệm chuyển đổi giao thức, dữ liệu và lỗi. Khi kết hợp Dependency Inversion, Dependency Injection và kiểm thử hợp đồng, nhóm phát triển có thể thay đổi nhà cung cấp hoặc cách triển khai tích hợp với phạm vi ảnh hưởng nhỏ hơn, đồng thời giữ cách cộng tác ổn định giữa các thành phần.

