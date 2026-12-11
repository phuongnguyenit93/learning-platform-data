# Thiết kế hợp đồng theo nhu cầu bên sử dụng

**Chương:** Bài thực hành  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Bài thực hành này giúp người học thiết kế một contract dựa trên điều bên sử dụng thực sự cần, thay vì sao chép cấu trúc dữ liệu hoặc API của thành phần cung cấp. Bạn sẽ phân tích một consumer, xác định quyết định nghiệp vụ mà nó cần thực hiện, thiết kế port cùng kiểu request/result/error do phía ứng dụng sở hữu, sau đó kiểm thử contract và ánh xạ một implementation cụ thể ở adapter.

Tình huống xuyên suốt là luồng đặt hàng cần giữ chỗ tồn kho. Hệ thống Inventory hiện có một API kỹ thuật trả về entity và exception của persistence layer. Nhóm Checkout đang sử dụng trực tiếp các kiểu đó, khiến thay đổi schema hoặc implementation Inventory lan sang Checkout. Nhiệm vụ của bạn là tạo một hợp đồng nhỏ, diễn đạt đúng nhu cầu của Checkout, đồng thời vẫn để Inventory kiểm soát dữ liệu và quy tắc giữ chỗ của mình.

Bạn có thể thực hiện bài tập bằng Java 17 trở lên. Các đoạn mã là khung minh họa; tên package và chi tiết framework có thể điều chỉnh theo dự án. Trọng tâm đánh giá là chất lượng hợp đồng, hướng phụ thuộc và khả năng kiểm chứng, không phải số lượng interface được tạo.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn cần có khả năng:

1. Xác định consumer, mục tiêu và quyết định mà consumer cần đưa ra.
2. Phân biệt dữ liệu consumer cần với dữ liệu provider đang lưu hoặc công bố.
3. Thiết kế contract có đầu vào, kết quả, lỗi và semantics rõ ràng.
4. Chọn giao tiếp đồng bộ hoặc bất đồng bộ dựa trên nhu cầu sử dụng.
5. Đặt port ở phía consumer/application và giữ kiểu persistence/provider trong adapter.
6. Viết test cho hành vi consumer quan sát được và contract của implementation.
7. Đánh giá khả năng thay đổi provider mà không buộc consumer biết chi tiết nội bộ.

## 2. Tình huống: Checkout cần giữ chỗ tồn kho

Ứng dụng bán hàng có hai module:

- **Checkout** sở hữu luồng đặt hàng và cần biết liệu các dòng hàng có thể được giữ chỗ để tiếp tục bước thanh toán.
- **Inventory** sở hữu số lượng tồn, kho, reservation và chính sách chống bán vượt.

Inventory hiện có một repository Spring Data và entity JPA:

```java
@Entity
@Table(name = "inventory_item")
public class InventoryItemEntity {
    @Id
    private UUID id;

    private UUID productId;
    private String warehouseCode;
    private int onHand;
    private int reserved;
    private Instant lastReconciledAt;

    // getters/setters và mapping persistence
}
```

Một service cũ cung cấp entity và exception trực tiếp:

```java
@Service
public class InventoryService {
    private final SpringDataInventoryRepository repository;

    public InventoryService(SpringDataInventoryRepository repository) {
        this.repository = repository;
    }

    public InventoryItemEntity reserve(
        UUID productId,
        String warehouseCode,
        int quantity
    ) {
        var item = repository.findByProductIdAndWarehouseCode(
            productId, warehouseCode
        ).orElseThrow(InventoryItemNotFoundException::new);

        if (item.getOnHand() - item.getReserved() < quantity) {
            throw new InsufficientInventoryException();
        }

        item.setReserved(item.getReserved() + quantity);
        return repository.save(item);
    }
}
```

Checkout sử dụng service theo cách sau:

```java
public class CheckoutService {
    private final InventoryService inventory;

    public CheckoutService(InventoryService inventory) {
        this.inventory = inventory;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        for (var line : command.lines()) {
            InventoryItemEntity item = inventory.reserve(
                line.productId(), line.warehouseCode(), line.quantity()
            );
            // Checkout đọc item.getReserved() và item.getWarehouseCode()
        }

        // tiếp tục tạo payment request và xác nhận đơn
        return CheckoutResult.pendingPayment(command.orderId());
    }
}
```

Thiết kế này tạo ra một số vấn đề:

- Checkout biết `InventoryItemEntity`, tên cột và chi tiết ORM.
- Checkout phụ thuộc vào `InventoryService` cụ thể thay vì một capability contract.
- Exception persistence/domain của Inventory có thể lan sang Checkout.
- Checkout có thể bắt đầu dựa vào field `reserved`, `warehouseCode` hoặc quan hệ entity mà nó không sở hữu.
- Nếu Inventory thay schema, đổi ORM hoặc tính reservation theo nhiều kho, Checkout có thể phải sửa dù nhu cầu nghiệp vụ không đổi.

## 3. Phần A — Phân tích nhu cầu consumer trước khi viết interface

Trước khi thiết kế contract, hãy viết rõ Checkout cần làm gì sau khi yêu cầu giữ chỗ.

### 3.1. Xác định câu hỏi của consumer

Checkout cần biết:

- Có giữ được toàn bộ số lượng yêu cầu không?
- Nếu không, lý do là hết hàng, sản phẩm không bán được hay Inventory tạm thời không sẵn sàng?
- Nếu giữ chỗ thành công, mã reservation nào được dùng để xác nhận hoặc giải phóng sau này?
- Reservation có hiệu lực tới thời điểm nào nếu nghiệp vụ có TTL?
- Có thể retry cùng yêu cầu mà không tạo reservation trùng không?

Checkout không cần biết:

- Inventory lưu entity trong bảng nào;
- cột `onHand` và `reserved` được tính hoặc cập nhật ra sao;
- Inventory dùng JPA, JDBC hay một kho dữ liệu khác;
- cách Inventory chọn warehouse nội bộ nếu consumer đã gửi chính sách/địa điểm phù hợp;
- object hoặc exception cụ thể của persistence provider.

### 3.2. Bài tập: viết consumer need statement

Hoàn thành câu sau bằng ngôn ngữ nghiệp vụ, không dùng tên class hoặc method hiện tại:

> Khi ________, Checkout cần ________ để có thể ________. Nếu không thể hoàn thành, Checkout cần phân biệt ________ và ________ để quyết định ________.

Một câu trả lời mẫu:

> Khi khách hàng gửi yêu cầu đặt hàng, Checkout cần yêu cầu Inventory giữ chỗ các dòng hàng và nhận kết quả cùng mã reservation để có thể tiếp tục thanh toán. Nếu không thể hoàn thành, Checkout cần phân biệt trường hợp không đủ hàng với lỗi tạm thời hoặc kết quả chưa xác định để quyết định từ chối, thử lại hay tra cứu trạng thái.

Consumer need statement giúp giới hạn contract. Nếu một field không giúp Checkout đưa ra quyết định hoặc thực hiện bước tiếp theo, hãy hỏi liệu field đó có cần nằm trong public contract hay chỉ thuộc implementation.

### 3.3. Xác định owner của từng dữ liệu

| Dữ liệu | Owner | Consumer có cần không? | Cách công bố phù hợp |
|---|---|---|---|
| Product ID | Catalog/Order | Có | `ProductId` hoặc UUID theo contract |
| Quantity yêu cầu | Checkout/Order | Có | Số lượng dương trong request |
| Warehouse lựa chọn | Quy tắc Checkout hoặc Inventory | Tùy nghiệp vụ | Gửi warehouse preference nếu Checkout được quyền chọn |
| On-hand quantity | Inventory | Thường không | Giữ nội bộ |
| Reserved quantity tổng | Inventory | Thường không | Không công bố entity/field lưu trữ |
| Reservation ID | Inventory tạo, Checkout tham chiếu | Có nếu cần confirm/release | `ReservationId` |
| Reservation expiry | Inventory quyết định | Có nếu Checkout cần hiển thị/điều phối | `expiresAt` trong kết quả nếu thuộc contract |
| Last reconciliation timestamp | Inventory | Không | Giữ nội bộ |

Không phải mọi dữ liệu provider có đều cần được đưa vào contract. Chỉ công bố những thông tin có ý nghĩa với consumer và có owner cùng semantics rõ ràng.

## 4. Phần B — Thiết kế contract nhỏ theo nhu cầu Checkout

Từ consumer need statement, thiết kế một port có tên mô tả capability. Ví dụ:

```java
public interface InventoryReservationPort {
    ReservationOutcome reserve(ReservationRequest request);
}
```

Tên `InventoryReservationPort` diễn đạt khả năng Checkout cần. Nó không tiết lộ service cụ thể, repository hoặc cách provider triển khai.

### 4.1. Thiết kế request type

```java
public record ReservationLine(
    UUID productId,
    int quantity
) {
    public ReservationLine {
        Objects.requireNonNull(productId, "productId");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}

public record ReservationRequest(
    UUID orderId,
    List<ReservationLine> lines,
    String idempotencyKey
) {
    public ReservationRequest {
        Objects.requireNonNull(orderId, "orderId");
        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("at least one line is required");
        }
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException("idempotencyKey is required");
        }
    }
}
```

Hãy quyết định có cần `warehouseCode` trong request hay không. Nếu Checkout được quyền chỉ định kho, field đó thuộc contract. Nếu Inventory tự chọn kho theo chính sách của nó, gửi warehouse cụ thể sẽ làm lộ implementation và giới hạn quyền quyết định của provider.

`idempotencyKey` có ý nghĩa khi caller có thể retry cùng một yêu cầu sau timeout. Contract cần quy định key ổn định trong phạm vi một ý định đặt chỗ; một lần thử nghiệp vụ mới có thể cần key khác theo policy.

### 4.2. Thiết kế result theo quyết định của consumer

```java
public record ReservationId(String value) {
    public ReservationId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("reservation id is required");
        }
    }
}

public record ReservationOutcome(
    ReservationStatus status,
    ReservationId reservationId,
    Instant expiresAt
) {}

public enum ReservationStatus {
    RESERVED,
    REJECTED,
    PENDING,
    UNKNOWN
}
```

Consumer cần phân biệt kết quả đã giữ chỗ, bị từ chối, đang xử lý và chưa xác định. Không nên gộp `PENDING` hoặc `UNKNOWN` thành `REJECTED`: nếu timeout xảy ra sau khi Inventory đã tạo reservation nhưng response bị mất, retry như một yêu cầu mới có thể giữ chỗ hai lần.

Contract cần xác định invariant của từng trạng thái:

| Status | Ý nghĩa | Checkout có thể làm gì? |
|---|---|---|
| `RESERVED` | Inventory đã giữ chỗ và cấp ID | Tiếp tục bước tiếp theo; lưu reservation ID |
| `REJECTED` | Inventory xác nhận không giữ chỗ | Từ chối hoặc yêu cầu người dùng thay đổi giỏ hàng |
| `PENDING` | Yêu cầu đã được tiếp nhận nhưng chưa có kết quả cuối | Giữ workflow ở trạng thái chờ và tra cứu |
| `UNKNOWN` | Caller chưa thể xác định yêu cầu đã được thực hiện hay chưa | Tra cứu bằng idempotency key/correlation ID; không tự tạo ý định mới |

Nếu Inventory luôn xử lý đồng bộ và có thể xác định kết quả trước khi trả lời, có thể bỏ `PENDING` khỏi contract. Chỉ giữ các trạng thái mà consumer thực sự cần và implementation có thể đảm bảo.

### 4.3. Thiết kế error contract

Có hai cách phổ biến:

1. Trả các kết quả nghiệp vụ đã biết trong `ReservationOutcome`, và dùng exception cho lỗi kỹ thuật/tạm thời.
2. Dùng sealed result type để biểu diễn rõ mọi kết quả, bao gồm failure.

Ví dụ cách thứ nhất:

```java
public class InventoryTemporarilyUnavailable extends RuntimeException {
    public InventoryTemporarilyUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}

public class ReservationOutcomeUnknown extends RuntimeException {
    private final String idempotencyKey;

    public ReservationOutcomeUnknown(String idempotencyKey, Throwable cause) {
        super("reservation outcome is unknown", cause);
        this.idempotencyKey = idempotencyKey;
    }

    public String idempotencyKey() {
        return idempotencyKey;
    }
}
```

Không đưa `JpaSystemException`, `SQLException`, `HttpClientErrorException` hoặc exception của SDK vào port. Adapter phải chuyển chúng sang lỗi theo ngữ nghĩa mà consumer có thể xử lý.

### 4.4. Viết contract trước implementation

Hoàn thành bảng sau trước khi code:

| Thành phần hợp đồng | Câu hỏi cần trả lời | Quyết định của bạn |
|---|---|---|
| Tên port | Consumer cần capability nào? | `InventoryReservationPort` hoặc tên phù hợp |
| Request | Dữ liệu nào cần để yêu cầu giữ chỗ? | Product, quantity, order, idempotency... |
| Result | Consumer cần biết gì để quyết định tiếp? | Status, reservation ID, expiry... |
| Business rejection | Trường hợp từ chối nào là kết quả hợp lệ? | Insufficient stock, unavailable product... |
| Technical failure | Lỗi nào có thể retry? | Temporary unavailable, timeout... |
| Unknown outcome | Cách tra cứu và retry cùng ý định? | Idempotency key/correlation ID |
| Timing | Xử lý đồng bộ hay chấp nhận pending? | Nêu rõ semantics |
| Ownership | Ai định nghĩa và version contract? | Application/Checkout owner |

## 5. Phần C — Chọn giao tiếp theo nhu cầu consumer

Consumer-driven contract không có nghĩa mọi port phải là synchronous method. Hãy chọn hình thức giao tiếp theo điều Checkout cần.

### 5.1. Phương án đồng bộ

Nếu Checkout cần kết quả giữ chỗ ngay để quyết định có gọi Payment hay không, port đồng bộ là lựa chọn dễ hiểu:

```java
ReservationOutcome reserve(ReservationRequest request);
```

Checkout gọi port, nhận kết quả, rồi quyết định bước tiếp theo. Implementation có thể là in-process adapter hoặc HTTP/gRPC client; contract không công bố kiểu transport.

### 5.2. Phương án bất đồng bộ

Nếu giữ chỗ có thể mất nhiều thời gian và Checkout chấp nhận workflow pending, có thể dùng command/event:

- Checkout gửi `ReserveInventory` với `orderId` và `idempotencyKey`.
- Inventory xử lý và phát `ReservationConfirmed` hoặc `ReservationRejected`.
- Checkout cập nhật workflow theo event và chỉ tiếp tục payment khi có kết quả phù hợp.

Trong trường hợp này, contract phải định nghĩa correlation ID, trạng thái pending, timeout, duplicate delivery và cách tra cứu tiến trình. Không trả `RESERVED` ngay khi mới enqueue command.

### 5.3. Bài tập lựa chọn

Chọn một phương án cho tình huống và ghi lý do:

| Điều kiện | Đồng bộ thường phù hợp | Bất đồng bộ thường phù hợp |
|---|---|---|
| Caller cần kết quả để hoàn tất request hiện tại | Có | Không, trừ khi trả trạng thái pending |
| Xử lý thường rất nhanh và có timeout rõ | Có | Có thể, nhưng có thể thêm vận hành không cần thiết |
| Xử lý kéo dài, caller chấp nhận tra cứu sau | Ít phù hợp | Có |
| Nhiều consumer độc lập cần biết fact đã xảy ra | Không cần gọi từng consumer | Event phù hợp |
| Có workflow nhiều bước và compensation | Orchestrator có thể gọi đồng bộ | Workflow engine/command-event có thể phù hợp |

Không chọn event chỉ vì muốn giảm số interface hoặc vì message broker đã có sẵn. Phải nêu rõ lợi ích về availability, latency, ownership hoặc fan-out mà event mang lại và chi phí consistency/observability đi kèm.

## 6. Phần D — Đặt contract ở phía consumer và triển khai adapter

Trong kiến trúc hướng port/adapter, Checkout sở hữu nhu cầu giữ chỗ nên port thuộc application layer của Checkout. Inventory adapter hoặc integration module triển khai contract và ánh xạ sang API nội bộ/provider.

```text
checkout/
  application/
    PlaceOrderService.java
    InventoryReservationPort.java
    ReservationRequest.java
    ReservationOutcome.java
  domain/
    Order.java
    OrderLine.java

inventory-adapter/
  InventoryReservationAdapter.java
  InventoryEntityMapper.java
  InventoryProviderClient.java
```

Sơ đồ phụ thuộc mong muốn:

```mermaid
flowchart LR
    USECASE["Checkout use case"] --> PORT["InventoryReservationPort"]
    ADAPTER["Inventory adapter"] --> PORT
    ADAPTER --> PROVIDER["Inventory API / persistence"]
```

Use case và adapter cùng phụ thuộc vào contract; adapter phụ thuộc thêm vào implementation/provider. Checkout không cần import entity hoặc repository nội bộ của Inventory.

### 6.1. Adapter chuyển đổi request và result

Ví dụ khung adapter trong cùng process:

```java
@Component
final class LocalInventoryReservationAdapter
        implements InventoryReservationPort {
    private final InventoryReservationService service;

    LocalInventoryReservationAdapter(InventoryReservationService service) {
        this.service = service;
    }

    @Override
    public ReservationOutcome reserve(ReservationRequest request) {
        try {
            var result = service.reserve(
                request.orderId(),
                request.lines().stream()
                    .map(line -> new InventoryReservationLine(
                        line.productId(), line.quantity()
                    ))
                    .toList(),
                request.idempotencyKey()
            );

            return new ReservationOutcome(
                ReservationStatus.RESERVED,
                new ReservationId(result.reservationReference()),
                result.expiresAt()
            );
        } catch (InsufficientInventoryException ex) {
            return new ReservationOutcome(
                ReservationStatus.REJECTED, null, null
            );
        } catch (InventoryTemporarilyUnavailableException ex) {
            throw new InventoryTemporarilyUnavailable(
                "inventory is temporarily unavailable", ex
            );
        }
    }
}
```

Đây là ví dụ mapping, cần điều chỉnh theo API thực tế. Không nên bắt mọi exception rồi chuyển thành `REJECTED`; lỗi database, timeout hoặc lỗi lập trình có thể mang semantics khác. Nếu `InventoryReservationService` không thể phân biệt kết quả chưa xác định, contract phải bổ sung cơ chế tra cứu/reconciliation thay vì tự đoán.

### 6.2. Composition root nối implementation

Spring có thể inject adapter qua port:

```java
@Service
public class PlaceOrderService {
    private final InventoryReservationPort inventory;

    public PlaceOrderService(InventoryReservationPort inventory) {
        this.inventory = inventory;
    }
}
```

Use case không biết bean thực tế là `LocalInventoryReservationAdapter`, HTTP adapter hay fake trong test. Nếu có nhiều implementation, cấu hình cần chọn đúng một bean hoặc dùng qualifier theo một quyết định kiến trúc rõ ràng.

## 7. Phần E — Kiểm thử contract từ góc nhìn consumer

Contract cần được kiểm tra bằng ví dụ sử dụng, không chỉ bằng việc interface compile được.

### 7.1. Unit test consumer với fake port

```java
final class FakeInventoryReservationPort
        implements InventoryReservationPort {
    private ReservationOutcome nextOutcome;
    private RuntimeException nextFailure;
    private ReservationRequest lastRequest;

    @Override
    public ReservationOutcome reserve(ReservationRequest request) {
        lastRequest = request;
        if (nextFailure != null) {
            throw nextFailure;
        }
        return nextOutcome;
    }

    void returnOutcome(ReservationOutcome outcome) {
        this.nextOutcome = outcome;
        this.nextFailure = null;
    }

    void failWith(RuntimeException failure) {
        this.nextFailure = failure;
    }

    ReservationRequest lastRequest() {
        return lastRequest;
    }
}
```

Test consumer có thể xác nhận:

- Checkout gửi đúng `orderId`, product và quantity;
- khi `RESERVED`, Checkout lưu reservation ID và tiếp tục đúng bước;
- khi `REJECTED`, Checkout không khởi tạo payment;
- khi tạm thời không sẵn sàng, Checkout trả lỗi hoặc trạng thái retry theo policy;
- khi outcome `UNKNOWN`, Checkout không tạo một reservation intent mới bằng idempotency key khác.

### 7.2. Ví dụ test cho một contract decision

```java
@Test
void doesNotStartPaymentWhenInventoryRejectsReservation() {
    inventory.returnOutcome(new ReservationOutcome(
        ReservationStatus.REJECTED, null, null
    ));

    var result = checkout.place(validCommand());

    assertThat(result.status()).isEqualTo(CheckoutStatus.REJECTED);
    assertThat(payment.lastRequest()).isNull();
}
```

Test này bảo vệ một cam kết của Checkout: chỉ bắt đầu thanh toán sau khi tồn kho được giữ chỗ. Nó không kiểm tra Checkout đã gọi method helper nào hoặc Inventory đã truy vấn bảng nào.

### 7.3. Contract test cho adapter

Adapter cần được kiểm tra rằng nó thực hiện đúng contract:

| Input/condition | Expected contract behavior |
|---|---|
| Request hợp lệ, đủ hàng | `RESERVED` với reservation ID |
| Không đủ hàng | `REJECTED` |
| Provider tạm thời không sẵn sàng | Lỗi tạm thời thuộc contract hoặc trạng thái retry rõ |
| Timeout sau khi request có thể đã xử lý | `UNKNOWN` hoặc tra cứu theo idempotency key |
| Cùng idempotency key được gửi lại | Không tạo reservation trùng theo semantics đã công bố |
| Provider thêm field nội bộ | Consumer contract không thay đổi nếu field không thuộc contract |

Nếu có nhiều adapter, chạy cùng contract test suite trên từng implementation. Điều này giúp xác minh chúng có thể thay thế nhau trong phạm vi semantics đã cam kết.

## 8. Phần F — Kiểm tra khả năng thay đổi provider

Giả sử Inventory thay đổi implementation:

- từ JPA sang JDBC;
- từ một bảng tồn kho sang service phân bổ nhiều kho;
- từ local call sang HTTP service;
- thay entity `InventoryItemEntity` bằng một mô hình nội bộ khác.

Hãy xác định file nào phải thay đổi. Với contract đã thiết kế tốt, các thay đổi persistence/provider nên nằm trong Inventory implementation hoặc adapter. Checkout chỉ cần sửa nếu nhu cầu nghiệp vụ hoặc contract thực sự thay đổi.

### 8.1. Bài tập: mô phỏng một thay đổi

Chọn một trong các thay đổi giả định:

1. Inventory không còn trả `InventoryItemEntity`, chỉ trả reservation reference.
2. Inventory đổi tên field `reserved` thành một cấu trúc allocation theo warehouse.
3. Inventory dùng một provider ngoài và trả status `QUEUED` khi chưa có kết quả cuối.
4. Inventory hỗ trợ partial reservation thay vì chỉ all-or-nothing.

Trả lời:

- Contract hiện tại có đủ để Checkout xử lý thay đổi không?
- Adapter nào phải sửa?
- Có cần thay đổi request/result/error contract không?
- Nếu contract thay đổi, consumer cũ có thể tiếp tục hoạt động không?
- Test nào sẽ phát hiện breaking change?

Ví dụ, nếu provider đổi `reserved` thành allocation theo nhiều warehouse nhưng Checkout chỉ cần biết reservation thành công và reservation ID, adapter có thể hấp thụ thay đổi mà không đổi contract. Nếu Inventory bổ sung partial reservation, đó có thể là một capability mới ảnh hưởng quyết định của Checkout; cần thiết kế semantics rõ trước khi thêm vào contract.

## 9. Tiêu chí đánh giá hợp đồng

Một contract tốt không nhất thiết có ít field nhất. Nó có đúng thông tin mà consumer cần và tránh công bố chi tiết mà consumer không nên biết.

| Tiêu chí | Câu hỏi đánh giá | Dấu hiệu tốt |
|---|---|---|
| Consumer-driven | Contract bắt đầu từ nhu cầu của ai? | Mỗi field/method gắn với một quyết định hoặc hành động của consumer |
| Ownership | Ai định nghĩa và duy trì contract? | Owner rõ; provider không tự ý thay semantics |
| Minimality | Có field nào chỉ phục vụ implementation không? | Không lộ entity, repository hoặc SDK model |
| Semantics | Status và lỗi có ý nghĩa rõ không? | Consumer biết cần tiếp tục, từ chối, retry hay tra cứu |
| Stability | Provider có thể thay implementation độc lập không? | Mapping và provider-specific types nằm trong adapter |
| Testability | Có thể kiểm tra consumer và adapter riêng không? | Fake port và contract tests có ví dụ cụ thể |
| Compatibility | Thêm/sửa field được quản lý ra sao? | Có version/deprecation policy khi cần |
| Timing | Đồng bộ/bất đồng bộ có rõ không? | Không nhầm accepted với completed |
| Observability | Có thể lần theo yêu cầu không? | Có request/correlation/idempotency ID phù hợp |

## 10. Các lỗi thiết kế cần tránh

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Sao chép toàn bộ provider DTO thành contract | Contract mang chi tiết không cần thiết và dễ đổi theo provider | Chỉ giữ dữ liệu consumer cần |
| Trả JPA entity qua port | Consumer phụ thuộc persistence schema và lifecycle | Trả application-owned result/DTO |
| Tạo interface nhưng vẫn dùng SDK type | Dependency leakage vẫn tồn tại | Tạo request/result/error type trung lập |
| Đưa mọi lỗi thành `false` | Caller không phân biệt decline, retry và unknown | Error/status contract có semantics rõ |
| Trả success khi mới enqueue command | Caller hiểu nhầm request đã hoàn tất | Trả accepted/pending và operation ID |
| Bỏ idempotency khi retry | Có thể tạo reservation hoặc tác dụng phụ trùng | Định nghĩa idempotency key trong contract |
| Cho provider quyết định API của consumer | Contract phản ánh cấu trúc provider hơn nhu cầu sử dụng | Để consumer/application sở hữu port |
| Tạo abstraction tổng quát cho mọi provider | Contract quá rộng và khó hiểu | Bắt đầu từ capability cụ thể của consumer |
| Thêm field dự phòng “có thể cần sau này” | Tăng bề mặt contract và nghĩa vụ tương thích | Chỉ thêm khi có use case và owner rõ |
| Không có contract tests | Thay adapter có thể làm thay đổi semantics | Shared contract tests cho từng implementation |

## 11. Bài nộp thực hành

Hoàn thành các đầu ra sau cho tình huống Checkout–Inventory:

1. **Consumer need statement:** 1–3 câu mô tả nhu cầu và quyết định của Checkout.
2. **Dependency leakage inventory:** liệt kê các kiểu provider/ORM đang bị lộ và nơi sử dụng.
3. **Contract proposal:** port, request, result, status và error contract; giải thích từng field.
4. **Interaction choice:** chọn đồng bộ hoặc bất đồng bộ, nêu lý do và semantics pending/timeout nếu có.
5. **Dependency diagram:** thể hiện Checkout application, port, adapter và Inventory implementation.
6. **Consumer tests:** ít nhất một trường hợp thành công, một trường hợp từ chối và một lỗi/unknown outcome có ý nghĩa.
7. **Adapter contract tests:** chứng minh mapping provider sang application contract.
8. **Change scenario:** giải thích tác động khi provider đổi schema hoặc implementation.
9. **Decision note:** ghi rõ điều gì thuộc contract, điều gì là implementation và owner của mỗi phần.

## 12. Đáp án tham khảo rút gọn

Một thiết kế có thể chấp nhận được:

```java
public interface InventoryReservationPort {
    ReservationOutcome reserve(ReservationRequest request);
}

public record ReservationRequest(
    UUID orderId,
    List<ReservationLine> lines,
    String idempotencyKey
) {}

public record ReservationOutcome(
    ReservationStatus status,
    ReservationId reservationId,
    Instant expiresAt
) {}

public enum ReservationStatus {
    RESERVED,
    REJECTED,
    PENDING,
    UNKNOWN
}
```

Các điểm cần có trong lời giải:

- Port nằm ở application boundary của Checkout vì Checkout là consumer đang cần capability.
- Request chỉ chứa order, product, quantity và idempotency key nếu các trường đó cần cho quyết định giữ chỗ.
- Entity, repository, ORM exception và provider DTO không xuất hiện trong chữ ký.
- `RESERVED` chỉ được trả khi Inventory xác nhận đã giữ chỗ; `PENDING`/`UNKNOWN` không bị xem là thành công hoặc từ chối.
- Adapter ánh xạ provider result/error sang contract và giữ chi tiết persistence/provider ở bên trong.
- Checkout test qua port; adapter có contract/integration tests riêng.
- Nếu dùng async, phải có correlation/operation ID, trạng thái pending và cơ chế tra cứu; không chỉ publish event rồi giả định reservation đã hoàn tất.

Đây không phải đáp án duy nhất. Một contract khác có thể tốt hơn nếu nó diễn đạt đúng nhu cầu consumer, làm rõ semantics và có bằng chứng test. Nếu Checkout cần partial allocation hoặc chọn warehouse, contract cần thể hiện những capability đó; không nên sao chép mọi field của Inventory chỉ để tránh phải suy nghĩ về nhu cầu.

## 13. Thang tự đánh giá

| Mức | Mô tả |
|---|---|
| Chưa đạt | Contract chủ yếu sao chép provider entity/DTO; chưa xác định consumer decision; lỗi và trạng thái mơ hồ |
| Đạt một phần | Có port và DTO riêng nhưng còn lộ kiểu provider, chưa làm rõ timeout/idempotency hoặc chưa có test consumer |
| Đạt | Contract bám nhu cầu Checkout, tách kiểu provider, có error/status semantics và test hành vi chính |
| Tốt | Có owner/version strategy, shared adapter contract tests, xử lý unknown outcome và mô phỏng provider change |
| Rất tốt | Contract tối giản nhưng đủ dùng, có bằng chứng consumer, compatibility và observability; giải thích rõ trade-off đồng bộ/bất đồng bộ |

## 14. Checklist review trước khi chấp nhận contract

- [ ] Consumer và quyết định cần đưa ra đã được mô tả bằng ngôn ngữ nghiệp vụ.
- [ ] Mỗi method/field trong contract đều có consumer use case cụ thể.
- [ ] Request/result không chứa JPA entity, SDK DTO hoặc framework type không cần thiết.
- [ ] Provider-specific exception được ánh xạ sang error contract.
- [ ] Trạng thái thành công, từ chối, pending và unknown được phân biệt đúng khi cần.
- [ ] Idempotency và retry có semantics rõ cho thao tác có tác dụng phụ.
- [ ] Đồng bộ/bất đồng bộ được chọn theo nhu cầu kết quả và consistency.
- [ ] Port nằm ở phía module cần capability; adapter phụ thuộc vào port.
- [ ] Consumer tests không khóa implementation nội bộ.
- [ ] Adapter tests xác minh mapping và có thể chạy trên nhiều implementation.
- [ ] Có owner và cách quản lý thay đổi contract.
- [ ] Có thể mô tả file/module nào sẽ thay đổi nếu provider đổi implementation.

## 15. Kết luận

Thiết kế hợp đồng theo nhu cầu bên sử dụng bắt đầu từ câu hỏi consumer cần làm gì và cần biết điều gì để quyết định. Từ đó, xác định dữ liệu tối thiểu, kết quả, lỗi, semantics thời gian và khả năng retry; đặt port ở phía consumer/application; giữ entity, repository, SDK và provider detail trong adapter.

Một contract tốt không phải bản sao thu nhỏ của API provider. Nó là cam kết có owner, có ngữ nghĩa và có test, đủ để consumer hoàn thành công việc trong khi provider có thể thay đổi implementation độc lập. Khi lựa chọn đồng bộ hay bất đồng bộ, hãy làm rõ caller cần kết quả khi nào và chấp nhận consistency nào. Kiểm chứng contract bằng test consumer, adapter và một kịch bản thay đổi provider để chứng minh rằng ranh giới thực sự giảm tác động dây chuyền.
