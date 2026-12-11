# Kiểm thử hành vi qua hợp đồng công khai

**Chương:** Kiểm thử thiết kế  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Một thành phần được thiết kế để liên kết lỏng cần cho phép caller sử dụng nó qua một hợp đồng rõ ràng. Hợp đồng đó có thể là public method của application service, port/interface, HTTP API, message schema hoặc một giao thức trao đổi dữ liệu. Khi kiểm thử, nếu test truy cập field private, gọi helper nội bộ hoặc xác nhận chính xác từng bước triển khai, test sẽ gắn chặt với cấu trúc bên trong. Một refactor giữ nguyên hành vi có thể làm test thất bại dù caller không nhận thấy thay đổi nào.

Kiểm thử qua hợp đồng công khai tập trung vào điều caller có thể quan sát và dựa vào: đầu vào hợp lệ, kết quả, trạng thái, lỗi, tác dụng phụ được cam kết và các quy tắc tương tác tại ranh giới. Cách kiểm thử này giúp phát hiện khi implementation vi phạm hợp đồng, đồng thời cho phép thay đổi cấu trúc bên trong mà không phải viết lại toàn bộ test.

Trong module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, cách tiếp cận này hỗ trợ kiểm chứng encapsulation, Dependency Inversion, dependency injection và các adapter. Bài học trình bày cách xác định hợp đồng cần kiểm thử, chọn đúng ranh giới, dùng test double có chủ đích, kiểm thử API và event contract, tránh test phụ thuộc implementation, đồng thời duy trì test suite khi hợp đồng tiến hóa.

## 1. Hợp đồng công khai là gì?

Hợp đồng công khai là những cam kết mà caller được phép dựa vào khi cộng tác với một thành phần. “Công khai” ở đây không chỉ có nghĩa là khai báo `public` trong Java. Một phương thức package-private được các module cùng package sử dụng như ranh giới ổn định cũng có thể là hợp đồng nội bộ; một HTTP endpoint hoặc event schema là hợp đồng giữa các tiến trình.

Một hợp đồng thường bao gồm:

- **Khả năng:** thành phần cung cấp thao tác gì và caller dùng nó để đạt mục đích nào.
- **Đầu vào:** kiểu dữ liệu, điều kiện hợp lệ, đơn vị, giá trị mặc định và giới hạn.
- **Đầu ra:** kết quả, trạng thái, dữ liệu được bảo đảm và ý nghĩa của chúng.
- **Lỗi:** các trường hợp thất bại, mã lỗi hoặc exception công khai và hành vi caller có thể thực hiện.
- **Tác dụng phụ:** dữ liệu được ghi, event được phát, tài nguyên được tạo hoặc thay đổi bên ngoài được thực hiện.
- **Ngữ nghĩa thời gian:** đồng bộ hay bất đồng bộ, timeout, thứ tự, idempotency và thời điểm kết quả được xem là hoàn tất.
- **Tương thích:** những thay đổi nào được phép mà không buộc consumer sửa.

Ví dụ, `PaymentGateway.charge()` không chỉ cam kết trả về một object. Hợp đồng cần làm rõ `CAPTURED` nghĩa là tiền đã được thu, `AUTHORIZED` nghĩa là đã được ủy quyền nhưng chưa thu, `PENDING` nghĩa là đang xử lý và `UNKNOWN` nghĩa là caller chưa xác định được kết quả. Nếu các trạng thái này bị gộp, caller có thể đưa ra quyết định sai dù kiểu trả về vẫn không đổi.

### 1.1. Hợp đồng không đồng nghĩa với cấu trúc nội bộ

Caller có thể dựa vào việc một đơn hàng được lưu thành công và trả về mã đơn hàng. Caller không nhất thiết được dựa vào việc implementation gọi `validateAddress()` trước `calculateTax()` hoặc dùng một lớp `OrderMapperV2` cụ thể.

Một quy tắc nội bộ chỉ trở thành hợp đồng nếu caller hoặc một thành phần khác được phép phụ thuộc vào nó. Trước khi viết test, hãy xác định cam kết nào thực sự có ý nghĩa với người sử dụng thành phần.

## 2. Vì sao kiểm thử qua hợp đồng giúp giảm coupling?

Giả sử `OrderPlacementService` có thể được triển khai theo nhiều cách:

- ban đầu dùng một repository và inventory adapter đồng bộ;
- sau đó chuyển sang một reservation service khác;
- tiếp theo bổ sung outbox để phát event;
- cuối cùng thay cách tính phí giao hàng hoặc cách lưu đơn.

Nếu test kiểm tra các field private, constructor nội bộ, tên helper hoặc số lần gọi một method không thuộc hợp đồng, test sẽ buộc implementation giữ nguyên cấu trúc. Nhóm phát triển sẽ ngại refactor vì phải sửa nhiều test không phản ánh thay đổi hành vi.

Nếu test kiểm tra hợp đồng, cùng một bộ test có thể chạy với implementation cũ và mới. Miễn là caller nhận cùng kết quả và các cam kết quan sát được vẫn đúng, thay đổi nội bộ không cần làm test thất bại.

| Kiểm thử phụ thuộc implementation | Kiểm thử qua hợp đồng công khai |
|---|---|
| Đọc field private hoặc trạng thái nội bộ | Gọi public operation và quan sát kết quả |
| Kiểm tra helper nào được gọi | Kiểm tra tác dụng phụ mà hợp đồng cam kết |
| Xác nhận thứ tự mọi method nội bộ | Chỉ xác nhận thứ tự nếu caller phụ thuộc vào thứ tự đó |
| Mock lớp cụ thể và constructor nội bộ | Dùng port/fake theo hợp đồng |
| Test thất bại khi đổi cách tổ chức lớp | Test tiếp tục qua khi hành vi được giữ nguyên |
| Có thể bỏ sót API sai nhưng nội bộ đúng theo kỳ vọng test | Phát hiện vi phạm tại ranh giới caller thực sự sử dụng |

Kiểm thử hợp đồng không có nghĩa là chỉ kiểm tra happy path hoặc bỏ qua implementation. Unit test, integration test và performance test vẫn cần thiết. Điểm khác biệt là mỗi test nên kiểm tra điều phù hợp với ranh giới và trách nhiệm của nó.

## 3. Chọn đúng ranh giới để kiểm thử

Một ứng dụng thường có nhiều loại hợp đồng. Mỗi loại cần mức kiểm thử khác nhau.

| Ranh giới | Hợp đồng cần bảo vệ | Cách kiểm thử phù hợp |
|---|---|---|
| Domain object | Invariant và hành vi nghiệp vụ | Unit test qua public method của domain |
| Application use case | Luồng nghiệp vụ, kết quả, lỗi và port được sử dụng | Unit test với fake port |
| Port và adapter | Ngữ nghĩa chung mà mọi implementation phải đáp ứng | Shared contract test suite |
| HTTP API | Method, path, request/response schema, status và lỗi | Controller/API contract test |
| Event/message | Event type, schema, semantics và delivery behavior | Producer/consumer contract test |
| Persistence adapter | Mapping, query, transaction và constraint | Integration test với database phù hợp |
| Hệ thống tích hợp | Giao tiếp thật với provider hoặc broker | Integration/sandbox test |

Không cần kiểm thử mọi ranh giới bằng một loại test. Ví dụ, unit test use case không chứng minh JSON của HTTP API đúng schema; controller test không chứng minh transaction database hoạt động đúng. Hãy để mỗi nhóm test bảo vệ một hợp đồng cụ thể.

## 4. Ví dụ: kiểm thử use case qua public contract

Giả sử ứng dụng cung cấp use case đặt hàng. Caller gửi thông tin sản phẩm và số lượng; use case giữ chỗ tồn kho, lưu đơn và trả về mã đơn. Hợp đồng ứng dụng có thể được mô tả bằng các kiểu:

```java
public record PlaceOrderCommand(
    UUID customerId,
    List<OrderLineRequest> lines
) {}

public record OrderLineRequest(UUID productId, int quantity) {}

public record PlaceOrderResult(UUID orderId, OrderStatus status) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult place(PlaceOrderCommand command);
}
```

Use case phụ thuộc vào port do ứng dụng sở hữu:

```java
public interface InventoryPort {
    Reservation reserve(ReservationRequest request);
}

public interface OrderRepository {
    void save(Order order);
}
```

Caller được phép dựa vào kết quả `PlaceOrderResult`, các lỗi công khai như `OutOfStock` và cam kết rằng đơn chỉ được xác nhận sau khi reservation thành công. Caller không cần biết service dùng thuật toán kiểm tra tồn kho nào hoặc entity được map sang database ra sao.

### 4.1. Dùng fake theo hợp đồng

Một fake có thể mô phỏng hành vi của dependency mà không phụ thuộc thư viện bên ngoài:

```java
final class FakeInventory implements InventoryPort {
    private boolean available = true;
    private Reservation lastReservation;

    void setAvailable(boolean available) {
        this.available = available;
    }

    @Override
    public Reservation reserve(ReservationRequest request) {
        if (!available) {
            throw new OutOfStock(request.productId());
        }
        lastReservation = new Reservation("res-001", request.productId());
        return lastReservation;
    }

    Reservation lastReservation() {
        return lastReservation;
    }
}
```

Fake này thực hiện hợp đồng ở mức cần cho test: giữ chỗ thành công hoặc báo hết hàng. Nó không cần giả lập mọi chi tiết của Inventory thật. Nếu fake có quá nhiều cờ và nhánh để bắt chước implementation, hãy cân nhắc dùng một mock/fake nhỏ hơn hoặc chạy contract test trên adapter thật.

### 4.2. Kiểm tra hành vi caller quan sát được

```java
class PlaceOrderUseCaseTest {
    private final FakeInventory inventory = new FakeInventory();
    private final InMemoryOrderRepository orders = new InMemoryOrderRepository();
    private final PlaceOrderUseCase useCase =
        new PlaceOrderService(inventory, orders);

    @Test
    void placesOrderWhenInventoryCanBeReserved() {
        var command = validCommand();

        var result = useCase.place(command);

        assertThat(result.status()).isEqualTo(OrderStatus.CONFIRMED);
        assertThat(orders.findById(result.orderId())).isPresent();
        assertThat(inventory.lastReservation()).isNotNull();
    }

    @Test
    void doesNotCreateConfirmedOrderWhenInventoryIsUnavailable() {
        inventory.setAvailable(false);

        assertThatThrownBy(() -> useCase.place(validCommand()))
            .isInstanceOf(OutOfStock.class);

        assertThat(orders.confirmedOrders()).isEmpty();
    }
}
```

Test tập trung vào kết quả mà caller có thể quan sát: đơn được xác nhận và lưu khi reservation thành công; đơn không được xác nhận khi tồn kho từ chối. Nó không kiểm tra tên helper, field private hoặc cách `PlaceOrderService` tổ chức các bước nội bộ.

Trong hệ thống thực tế, cần làm rõ transaction và thứ tự tác dụng phụ. Nếu reservation thành công nhưng lưu đơn thất bại, hệ thống có thể cần hủy reservation hoặc dùng saga/outbox. Hợp đồng và test cần bao phủ hành vi bù trừ nếu đó là cam kết của use case.

### 4.3. Chỉ xác minh lời gọi khi đó là một phần hợp đồng

Có lúc cần kiểm tra tương tác với port, ví dụ hợp đồng quy định không được gửi email khi đơn chưa xác nhận. Khi đó, kiểm tra `NotificationPort` không bị gọi là hợp lý vì đó là tác dụng phụ có ý nghĩa.

Không nên xác minh mọi lời gọi nội bộ theo thứ tự chỉ để khớp với code hiện tại. Nếu thứ tự không ảnh hưởng kết quả mà caller được phép dựa vào, test không cần ràng buộc nó.

## 5. Kiểm thử một port với nhiều implementation

Port tạo ra một hợp đồng mà nhiều adapter có thể triển khai. Một cách mạnh để kiểm chứng là viết một bộ contract test dùng chung và chạy nó với từng implementation.

Giả sử `DocumentStorage` có hai implementation: lưu file trên filesystem và lưu trên object storage. Cả hai phải đáp ứng cùng cam kết:

- lưu nội dung thành công trả về key có thể dùng để tải lại;
- tải key không tồn tại trả lỗi `DocumentNotFound`;
- không làm thay đổi nội dung đã lưu;
- lỗi tạm thời của provider được ánh xạ theo error contract;
- resource stream được đóng theo hợp đồng.

### 5.1. Shared contract test

```java
abstract class DocumentStorageContractTest {
    protected abstract DocumentStorage storage();

    @Test
    void storedContentCanBeLoadedWithoutModification() {
        var content = DocumentContent.of("hello contract".getBytes(UTF_8));

        var receipt = storage().store(content);
        var loaded = storage().load(receipt.key());

        assertThat(loaded.bytes()).containsExactly(content.bytes());
    }

    @Test
    void missingKeyUsesThePublicNotFoundError() {
        var unknownKey = new ObjectKey("missing-object-for-contract-test");

        assertThatThrownBy(() -> storage().load(unknownKey))
            .isInstanceOf(DocumentNotFound.class);
    }
}
```

Mỗi implementation cung cấp fixture riêng:

```java
class FileSystemStorageContractTest extends DocumentStorageContractTest {
    @Override
    protected DocumentStorage storage() {
        return new FileSystemDocumentStorage(tempDirectory());
    }
}

class S3StorageContractTest extends DocumentStorageContractTest {
    @Override
    protected DocumentStorage storage() {
        return new S3DocumentStorageAdapter(s3TestClient(), testBucket());
    }
}
```

Đây là khung minh họa; fixture của implementation từ xa cần môi trường test, bucket riêng hoặc emulator và cleanup. Không nên để contract test phụ thuộc vào dữ liệu thật của người dùng.

### 5.2. Vì sao shared contract test có giá trị?

Nếu filesystem adapter trả `IOException` trong khi S3 adapter trả `DocumentNotFound` cho cùng tình huống, hai implementation không thực hiện cùng hợp đồng. Shared test phát hiện khác biệt đó.

Khi thêm adapter thứ ba, nhóm chỉ cần chạy cùng bộ test. Khi thay implementation, caller vẫn được bảo vệ bởi các cam kết mà nó dựa vào. Đây là cách kiểm tra tính thay thế của implementation qua một port.

Không nên cố ép các implementation có chi tiết giống nhau. Filesystem và object storage có thể khác nhau về consistency, latency, giới hạn kích thước hoặc khả năng streaming. Nếu khác biệt ảnh hưởng caller, cần đưa ra capability hoặc hợp đồng riêng thay vì che giấu bằng một interface giả định mọi thứ giống hệt.

## 6. Kiểm thử hợp đồng HTTP

HTTP API là hợp đồng giữa provider và client. Test cần kiểm tra những gì client có thể quan sát: route, method, request schema, validation, response schema, status code, lỗi và semantics.

Ví dụ endpoint `POST /api/orders` nhận request DTO và trả response DTO. Một controller test bằng Spring MVC Test có thể xác nhận:

```java
@WebMvcTest(OrderController.class)
class OrderControllerContractTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    PlaceOrderUseCase placeOrder;

    @Test
    void createsOrderUsingThePublishedResponseShape() throws Exception {
        given(placeOrder.place(any()))
            .willReturn(new PlaceOrderResult(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                OrderStatus.CONFIRMED
            ));

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "22222222-2222-2222-2222-222222222222",
                      "lines": [{
                        "productId": "33333333-3333-3333-3333-333333333333",
                        "quantity": 2
                      }]
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.orderId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("CONFIRMED"));
    }

    @Test
    void rejectsInvalidQuantityWithTheDocumentedErrorShape() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "22222222-2222-2222-2222-222222222222",
                      "lines": [{
                        "productId": "33333333-3333-3333-3333-333333333333",
                        "quantity": 0
                      }]
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_ORDER_REQUEST"));
    }
}
```

Test này xác nhận API công bố status và JSON shape cụ thể. Nó không cần khởi tạo database hoặc kiểm tra cách use case lưu đơn; phần đó được bảo vệ bởi test use case và persistence adapter riêng.

### 6.1. Consumer-driven contract testing

Khi provider và consumer được phát triển bởi các nhóm hoặc deploy độc lập, consumer-driven contract testing có thể ghi nhận chính xác cách consumer sử dụng API. Consumer tạo một contract mô tả request và response mà nó dựa vào; provider chạy verification để chứng minh implementation đáp ứng contract đó.

Quy trình thường gồm:

1. Consumer mô tả interaction cần thiết, bao gồm method, path, headers, payload và response được kỳ vọng.
2. Contract được lưu và chia sẻ qua broker hoặc kho artifact phù hợp.
3. Provider chạy verification với các contract của consumer đã đăng ký.
4. Pipeline chặn phát hành nếu thay đổi làm một contract hiện hành thất bại, trừ khi có kế hoạch version/deprecation được thống nhất.
5. Nhóm theo dõi consumer thực tế và xóa contract cũ sau khi consumer không còn sử dụng.

Contract test không thay thế integration test end-to-end. Nó chứng minh hai bên đồng thuận về giao diện trao đổi, không nhất thiết chứng minh toàn bộ hệ thống ngoài production có latency, capacity hoặc dữ liệu thật phù hợp.

### 6.2. Tránh contract quá chặt

Consumer chỉ nên ghi lại những trường và semantics mà nó thực sự sử dụng. Nếu contract yêu cầu response phải có chính xác mọi field, một provider thêm field tùy chọn có thể làm test thất bại dù không phá caller.

Hãy phân biệt:

- trường bắt buộc và trường tùy chọn;
- giá trị cụ thể mà consumer dựa vào và giá trị chỉ cần đúng kiểu;
- thứ tự có ý nghĩa và thứ tự không được cam kết;
- lỗi mà consumer xử lý và lỗi không thuộc phạm vi của nó.

Một contract tốt bảo vệ điều consumer cần, không đóng băng mọi chi tiết của provider.

## 7. Kiểm thử hợp đồng event và message

Với event-driven system, publisher và consumer không gọi trực tiếp nhau nhưng vẫn phụ thuộc vào schema và semantics của event.

Publisher test cần xác nhận event chỉ được phát khi sự kiện nghiệp vụ thực sự xảy ra, payload đúng schema và các trường có đơn vị/ý nghĩa chính xác. Consumer test cần xác nhận nó có thể đọc schema đã công bố, xử lý event lặp an toàn và phản ứng với event không hợp lệ theo chính sách.

Ví dụ consumer nhận `OrderConfirmed`:

```java
class OrderConfirmedHandlerContractTest {
    private final InMemoryReceivableRepository receivables =
        new InMemoryReceivableRepository();
    private final OrderConfirmedHandler handler =
        new OrderConfirmedHandler(receivables);

    @Test
    void createsReceivableForAConfirmedOrder() {
        var event = new OrderConfirmed(
            "evt-001",
            "ORD-1042",
            "CUS-203",
            new BigDecimal("1250000.00"),
            Currency.getInstance("VND")
        );

        handler.handle(event);

        assertThat(receivables.findByOrderId("ORD-1042")).isPresent();
    }

    @Test
    void repeatedDeliveryDoesNotCreateDuplicateReceivable() {
        var event = validOrderConfirmedEvent("evt-duplicate");

        handler.handle(event);
        handler.handle(event);

        assertThat(receivables.countForEvent("evt-duplicate")).isEqualTo(1);
    }
}
```

Test thứ hai kiểm tra một cam kết có ý nghĩa với consumer: giao lại cùng event không tạo tác dụng phụ trùng. Để kiểm chứng idempotency thực sự, integration test cần dùng storage có constraint/transaction tương tự production; in-memory fake chỉ kiểm tra logic handler.

Không nên kiểm tra consumer đã gọi đúng một helper private hoặc đúng thứ tự mọi method nội bộ. Nếu hợp đồng quy định event chỉ được acknowledge sau khi transaction commit, integration test cần xác nhận ranh giới đó với broker/storage phù hợp.

## 8. Kiểm thử lỗi, thời gian và tác dụng phụ

Một hợp đồng không chỉ mô tả kết quả thành công. Test cần bảo vệ các cam kết khi dependency thất bại hoặc xử lý bất đồng bộ.

### 8.1. Lỗi công khai

Kiểm tra loại lỗi hoặc error code mà caller được phép dựa vào. Không kiểm tra nguyên văn message nội bộ nếu message không thuộc hợp đồng. Nếu API công bố `PAYMENT_OUTCOME_UNKNOWN`, test cần bảo đảm timeout không bị ánh xạ thành `PAYMENT_DECLINED`.

### 8.2. Timeout và deadline

Nếu hợp đồng cam kết caller không chờ quá một khoảng thời gian, cần test bằng clock/scheduler hoặc stub có kiểm soát. Tránh dùng `Thread.sleep()` dài và phụ thuộc thời gian máy chạy; ưu tiên fake clock hoặc virtual time nếu framework hỗ trợ.

### 8.3. Idempotency

Gửi cùng idempotency key nhiều lần và xác nhận tác dụng phụ chỉ được áp dụng theo semantics đã cam kết. Test cần phân biệt cùng một ý định được retry với một ý định mới có key mới.

### 8.4. Tác dụng phụ

Kiểm tra những tác dụng phụ caller được quyền dựa vào: đơn đã lưu, event outbox được ghi, reservation được giữ hoặc notification được xếp hàng. Không cần kiểm tra mọi lần gọi helper. Nếu tác dụng phụ chỉ là chi tiết triển khai, test ở tầng cao không nên khóa nó.

### 8.5. Thứ tự

Chỉ kiểm tra thứ tự khi thứ tự là một phần của semantics. Ví dụ, không được phát `OrderConfirmed` trước khi transaction xác nhận đơn commit nếu event mang ý nghĩa trạng thái đã lưu. Ngược lại, không cần kiểm tra thứ tự hai truy vấn độc lập nếu caller không quan sát được.

## 9. Tránh test brittle và test giả tạo

Một test có thể chạy nhanh nhưng vẫn gây hại nếu nó khóa implementation hoặc chỉ xác nhận mock được cấu hình theo đúng kết quả mong đợi.

### 9.1. Không test private method trực tiếp

Private method là chi tiết triển khai. Nếu logic đủ quan trọng để cần test riêng, hãy kiểm tra qua public behavior hoặc xem xét tách một abstraction có trách nhiệm thực sự. Không nên đổi private thành public chỉ để test có thể gọi nó.

### 9.2. Không mock mọi dependency

Mock quá nhiều có thể khiến test chỉ xác nhận các lời gọi giữa mock với nhau. Dùng fake cho port có hành vi cần kiểm soát; dùng implementation thật cho value object, domain model và các thành phần nhỏ không cần thay thế. Dùng integration test ở nơi semantics phụ thuộc vào framework hoặc hạ tầng thật.

### 9.3. Không xác minh mọi tương tác

`verify()` mọi lời gọi, số lần gọi và thứ tự làm test rất nhạy với refactor. Chỉ xác minh interaction khi nó là cam kết như “không gửi email nếu đơn bị từ chối” hoặc “dùng cùng idempotency key khi retry”.

### 9.4. Không so sánh toàn bộ object nội bộ không ổn định

So sánh response DTO hoặc giá trị công khai cần thiết. Tránh snapshot toàn bộ object chứa timestamp, random ID, metadata framework hoặc field không thuộc hợp đồng nếu những field đó không có ý nghĩa với caller.

### 9.5. Không viết test trùng với implementation

Nếu test chỉ sao chép thuật toán nội bộ hoặc cấu hình mock theo đúng lời gọi mà code hiện tại thực hiện, nó có thể qua ngay cả khi hợp đồng sai. Hãy bắt đầu từ ví dụ sử dụng và điều kiện đúng/sai mà caller cần.

## 10. Test double nào phù hợp với hợp đồng?

| Test double | Mục đích | Khi nên dùng |
|---|---|---|
| Dummy | Đối tượng chỉ được truyền vào nhưng không sử dụng | Lấp tham số không liên quan tới tình huống test |
| Stub | Trả dữ liệu đã định trước | Kiểm tra caller với các kết quả cụ thể |
| Fake | Implementation đơn giản nhưng có hành vi thật ở mức hợp đồng | Repository in-memory hoặc fake gateway có trạng thái |
| Mock | Ghi nhận tương tác để xác minh một cam kết | Kiểm tra tác dụng phụ hoặc lời gọi bắt buộc |
| Spy | Bọc đối tượng thật và quan sát một phần tương tác | Trường hợp cần thiết, nhưng nên hạn chế vì dễ gắn với implementation |

Test double nên thay thế một ranh giới mà caller thực sự phụ thuộc. Nếu phải mock các lớp nội bộ của cùng một module để test một use case, có thể cấu trúc module hoặc ranh giới trách nhiệm chưa rõ.

## 11. Duy trì test khi hợp đồng tiến hóa

Hợp đồng công khai có thể thay đổi, nhưng thay đổi cần được quản lý theo consumer.

### 11.1. Thay đổi tương thích

Ví dụ thường có thể tương thích nếu caller được thiết kế phù hợp:

- thêm trường response tùy chọn;
- thêm một endpoint mới;
- thêm một implementation mới của port mà không đổi semantics;
- tối ưu query hoặc cache bên trong mà không đổi kết quả được cam kết.

Test hợp đồng nên xác nhận caller vẫn nhận các trường bắt buộc và ý nghĩa không đổi. Không nên thất bại chỉ vì provider thêm field không liên quan.

### 11.2. Thay đổi phá vỡ

Ví dụ có nguy cơ phá vỡ:

- đổi tên hoặc xóa trường bắt buộc;
- đổi đơn vị hoặc ngữ nghĩa của số liệu;
- đổi lỗi mà caller đang xử lý;
- đổi `AUTHORIZED` thành `CAPTURED`;
- thay thao tác đồng bộ thành bất đồng bộ mà không đổi hợp đồng;
- bỏ cam kết idempotency hoặc thay đổi thứ tự event.

Khi thay đổi không tương thích, hãy version hóa API/schema hoặc triển khai giai đoạn chuyển tiếp. Cập nhật consumer contract và provider verification trước khi ngừng hợp đồng cũ.

### 11.3. Test là ví dụ sống của hợp đồng

Một contract test tốt có thể được đọc như ví dụ sử dụng. Tên test nên mô tả điều caller kỳ vọng, chẳng hạn `returnsPendingWhenPaymentOutcomeCannotBeConfirmed` thay vì `callsMapperThenRepository`. Khi hợp đồng thay đổi, cập nhật tài liệu, test và consumer theo cùng một quyết định.

## 12. Quy trình thiết kế test qua hợp đồng công khai

Khi thêm một thành phần hoặc refactor ranh giới hiện có, hãy thực hiện:

1. **Xác định caller.** Ai sử dụng thành phần: use case khác, controller, consumer hay hệ thống bên ngoài?
2. **Ghi các cam kết quan sát được.** Đầu vào, kết quả, lỗi, tác dụng phụ, thời gian, thứ tự và tính idempotent.
3. **Chọn ranh giới test.** Unit, port contract, HTTP/API, event, persistence hoặc integration.
4. **Viết ví dụ thành công và thất bại.** Dùng dữ liệu thực tế và nêu rõ điều kiện caller cần.
5. **Chọn test double phù hợp.** Fake/stub cho dependency; mock chỉ cho interaction là một phần hợp đồng.
6. **Chạy cùng contract suite trên các implementation.** Bảo đảm adapter mới có thể thay adapter cũ trong phạm vi cam kết.
7. **Kiểm tra tính tương thích.** Xác nhận consumer cũ không bị phá bởi thay đổi schema hoặc semantics.
8. **Rà soát độ nhạy với refactor.** Nếu đổi tên helper hoặc chuyển class mà test thất bại dù hành vi giữ nguyên, xem lại test đang phụ thuộc vào điều gì.
9. **Giữ test dễ đọc.** Tên test diễn đạt hành vi và kết quả mà caller quan sát được.

Trong code review, hãy hỏi: *Test này chứng minh điều gì mà một caller có thể dựa vào? Nếu thay implementation bằng một adapter khác tuân thủ cùng hợp đồng, test có còn hợp lệ không?* Nếu câu trả lời chưa rõ, hãy làm rõ ranh giới hoặc mục tiêu test.

## 13. Kết luận

Kiểm thử hành vi qua hợp đồng công khai giúp bảo vệ những cam kết thực sự giữa các thành phần: đầu vào, kết quả, lỗi, tác dụng phụ, thời gian và tương thích. Test tập trung vào những gì caller quan sát được nên ít bị ảnh hưởng khi implementation được refactor hoặc thay thế.

Hãy chọn đúng ranh giới, dùng fake hoặc mock theo hợp đồng, chạy shared contract test trên nhiều adapter và kiểm thử API/event schema ở mức consumer sử dụng. Chỉ ràng buộc thứ tự hoặc tương tác khi chúng là cam kết có ý nghĩa. Một bộ test được thiết kế quanh hợp đồng giúp nhóm thay đổi nội bộ tự tin hơn và phát hiện sớm khi một thay đổi vô tình phá vỡ caller.
