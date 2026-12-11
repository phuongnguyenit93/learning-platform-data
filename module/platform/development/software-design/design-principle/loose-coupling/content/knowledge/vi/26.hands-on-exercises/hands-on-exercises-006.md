# Thu hẹp dữ liệu truyền qua ranh giới và loại bỏ entity dùng chung

## Mục tiêu

Khi hai module cùng sử dụng một entity hoặc model persistence, ranh giới giữa chúng trở nên mong manh. Một module có thể đọc hoặc sửa trường mà module kia sở hữu; thay đổi schema có thể buộc nhiều consumer build và deploy cùng lúc; chi tiết ORM có thể lan ra API, message và logic nghiệp vụ. Một entity dùng chung thường khiến các module biết quá nhiều về cấu trúc nội bộ của nhau.

Bài thực hành này hướng dẫn bạn thu hẹp dữ liệu đi qua ranh giới và thay entity dùng chung bằng hợp đồng nhỏ theo mục đích sử dụng. Mỗi module giữ quyền sở hữu model và trạng thái nội bộ của mình. Consumer chỉ nhận dữ liệu cần thiết để hoàn thành use case, thông qua command, query result, DTO hoặc event được định nghĩa rõ.

Mục tiêu không phải tạo thật nhiều DTO hoặc đổi tên entity thành một class khác. Mục tiêu là giảm lượng thông tin mà consumer biết, giảm khả năng sửa dữ liệu ngoài quyền sở hữu và làm rõ semantics của giao tiếp.

Sau bài thực hành, bạn có thể:

- Nhận diện entity dùng chung làm lộ cấu trúc nội bộ giữa các module.
- Xác định module sở hữu dữ liệu và trách nhiệm thay đổi từng trường.
- Thu hẹp payload theo use case thay vì truyền toàn bộ entity.
- Thiết kế command, query result và event độc lập với ORM.
- Ánh xạ dữ liệu tại adapter hoặc application boundary.
- Giữ invariant và quyền ghi trong module sở hữu.
- Viết contract test để bảo vệ hợp đồng sau khi loại bỏ entity dùng chung.
- Thực hiện refactor theo từng bước mà không làm gián đoạn consumer.

## 1. Bối cảnh bài thực hành

Giả sử hệ thống bán hàng có hai module:

- **Sales** sở hữu đơn hàng, trạng thái đặt hàng, khách hàng và tổng tiền.
- **Fulfillment** chuẩn bị giao hàng dựa trên đơn đã được xác nhận.

Ban đầu, cả hai module cùng import một class OrderEntity từ package persistence. Fulfillment đọc entity này trực tiếp để lấy địa chỉ và dòng hàng. Một số luồng còn sửa trạng thái giao hàng trên cùng entity.

~~~mermaid
flowchart LR
    S[Sales module] --> E[Shared OrderEntity]
    F[Fulfillment module] --> E
    E --> DB[(Orders database)]
~~~

Cách làm ban đầu có vẻ tiện vì không cần mapping và hai module luôn dùng cùng kiểu dữ liệu. Nhưng nó tạo ra một số vấn đề:

- Fulfillment biết tên cột, quan hệ và annotation ORM của Sales.
- Sales đổi quan hệ JPA hoặc cách lưu địa chỉ có thể làm Fulfillment phải sửa.
- Fulfillment có thể thay đổi trường thuộc quyền sở hữu của Sales.
- Một entity có thể chứa dữ liệu cá nhân hoặc dữ liệu nội bộ không cần truyền sang Fulfillment.
- Mỗi consumer có thể tải cả graph entity dù chỉ cần vài trường.
- Unit test của Fulfillment có thể phải dựng persistence model và lazy relation.
- Hai module khó phát hành độc lập vì dùng chung model và dependency.

Mục tiêu refactor là để Sales công bố một hợp đồng nhỏ phục vụ Fulfillment. Fulfillment không cần biết Sales lưu OrderEntity như thế nào.

## 2. Nhận diện vấn đề trong code hiện tại

Đoạn code minh họa thiết kế ban đầu:

~~~java
// Shared persistence model imported by two modules
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    private CustomerEntity customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLineEntity> lines;

    @Embedded
    private AddressEmbeddable shippingAddress;

    private BigDecimal total;
    private String currency;
    private String paymentStatus;
    private String fulfillmentStatus;
    private Instant createdAt;
    private Instant updatedAt;
}
~~~

Fulfillment dùng entity trực tiếp:

~~~java
@Service
final class PrepareShipmentService {
    private final SpringDataOrderRepository orders;

    PrepareShipmentService(SpringDataOrderRepository orders) {
        this.orders = orders;
    }

    ShipmentPlan prepare(UUID orderId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();

        if (!"PAID".equals(order.getPaymentStatus())) {
            throw new IllegalStateException("Order is not paid");
        }

        return ShipmentPlan.from(
            order.getId(),
            order.getShippingAddress(),
            order.getLines()
        );
    }
}
~~~

Có ít nhất bốn vấn đề cần điều tra:

1. Fulfillment đang đọc trực tiếp entity và repository của Sales.
2. Fulfillment phụ thuộc tên trạng thái payment do Sales định nghĩa.
3. Payload chứa nhiều trường không cần cho việc chuẩn bị giao hàng.
4. Quan hệ lazy có thể khiến truy vấn hoặc lỗi persistence xuất hiện ở thời điểm không mong muốn.

Trước khi sửa, hãy lập danh sách trường thực sự cần cho use case. Không bắt đầu bằng cách sao chép toàn bộ OrderEntity thành FulfillmentOrderDto; làm vậy chỉ đổi tên model mà vẫn giữ coupling dữ liệu.

## 3. Xác định quyền sở hữu dữ liệu

Hãy phân loại từng trường theo module sở hữu và nhu cầu của consumer.

| Dữ liệu | Owner | Fulfillment cần? | Cách truyền đề xuất |
|---|---|---:|---|
| Order ID | Sales | Có | Order reference |
| Payment status | Sales hoặc Payment context | Chỉ cần biết có đủ điều kiện giao | Eligibility decision hoặc event |
| Fulfillment status | Fulfillment | Có, nội bộ | Fulfillment model riêng |
| Shipping address | Sales/Customer context theo ownership thực tế | Có | Snapshot địa chỉ giao hàng |
| Product ID | Catalog | Có | Product reference |
| Product display name | Catalog hoặc snapshot đơn hàng | Có thể cần | Tên tại thời điểm đặt hàng |
| Quantity | Sales order line | Có | Quantity trong shipment item |
| Unit price | Sales | Không cho việc đóng gói | Không truyền |
| Internal notes | Sales | Không | Không truyền |
| Customer email | Customer/Communication context | Không nhất thiết | Chỉ truyền nếu use case cần |
| Created/updated timestamp | Sales | Không nhất thiết | Chỉ truyền thời điểm nghiệp vụ liên quan |

Một số quyết định cần được thống nhất:

- Module nào là nguồn dữ liệu chuẩn?
- Fulfillment cần dữ liệu hiện tại hay snapshot tại thời điểm đặt hàng?
- Trường nào là bắt buộc, trường nào có thể vắng mặt?
- Có trường nào nhạy cảm hoặc không được phép truyền?
- Khi Sales đổi cấu trúc nội bộ, hợp đồng công khai có cần đổi không?
- Fulfillment có quyền cập nhật trạng thái Sales không?

Nếu Fulfillment cần ghi trạng thái chuẩn bị hoặc giao hàng, trạng thái đó nên thuộc model Fulfillment. Không thêm fulfillmentStatus vào shared entity chỉ để một module ghi vào entity của module khác.

## 4. Thiết kế payload tối thiểu theo use case

Một hợp đồng tốt chỉ chứa dữ liệu cần thiết cho một thao tác. Với use case chuẩn bị shipment, có thể dùng command hoặc query result như sau:

~~~java
public record PrepareShipmentCommand(
    UUID orderId,
    ShippingAddressSnapshot address,
    List<ShipmentItem> items
) {}

public record ShippingAddressSnapshot(
    String recipientName,
    String addressLine,
    String district,
    String city,
    String postalCode
) {}

public record ShipmentItem(
    String productReference,
    String displayName,
    int quantity
) {}
~~~

Đây là kiểu dữ liệu của hợp đồng ứng dụng, không phải entity persistence. Nó không chứa JPA annotation, lazy relation, database ID của CustomerEntity hoặc trường thanh toán không cần thiết.

Hãy kiểm tra payload bằng ba câu hỏi:

1. Consumer cần trường này để quyết định hoặc thực hiện điều gì?
2. Nếu trường này thay đổi, consumer có cần biết không?
3. Có thể thay trường bằng một giá trị hoặc quyết định nhỏ hơn không?

Ví dụ, nếu Fulfillment chỉ cần biết đơn đã đủ điều kiện giao hay chưa, không nhất thiết truyền toàn bộ paymentStatus. Sales có thể phát một sự kiện OrderReadyForFulfillment hoặc cung cấp một query result có trường eligible. Tuy nhiên, nếu Fulfillment cần giải thích lý do từ chối hoặc xử lý nhiều trạng thái, contract cần thể hiện các kết quả đó rõ ràng.

## 5. Phân biệt command, query result và event

Không nên dùng một DTO tổng quát cho mọi hướng giao tiếp.

| Loại hợp đồng | Mục đích | Ví dụ |
|---|---|---|
| Command | Yêu cầu một hành động | PrepareShipmentCommand |
| Query result | Trả dữ liệu consumer cần đọc | OrderFulfillmentDetails |
| Event | Thông báo sự kiện đã xảy ra | OrderReadyForFulfillment |
| Response/result | Kết quả của một thao tác | ShipmentPreparationResult |

Command mô tả ý định của caller. Query result cung cấp dữ liệu tại thời điểm truy vấn. Event mô tả sự thật đã xảy ra và thường được consumer xử lý bất đồng bộ.

Ví dụ event:

~~~java
public record OrderReadyForFulfillment(
    UUID orderId,
    Instant occurredAt,
    ShippingAddressSnapshot address,
    List<ShipmentItem> items,
    int schemaVersion
) {}
~~~

Event nên chứa snapshot cần thiết nếu consumer cần tái tạo hành động sau này. Nếu chỉ gửi orderId và yêu cầu Fulfillment gọi lại Sales để lấy dữ liệu, consumer có thêm runtime dependency và có thể không lấy được snapshot đúng thời điểm nếu dữ liệu đã thay đổi.

Ngược lại, event không nên sao chép toàn bộ entity. Chỉ đưa những trường mà consumer cần và producer cam kết duy trì trong hợp đồng.

## 6. Tạo port thuộc về module sở hữu

Sales có thể định nghĩa port đọc dữ liệu giao hàng:

~~~java
public interface OrderFulfillmentView {
    Optional<FulfillmentOrderDetails> findDetails(OrderId orderId);
}

public record FulfillmentOrderDetails(
    OrderId orderId,
    ShippingAddressSnapshot shippingAddress,
    List<ShipmentItem> items,
    FulfillmentEligibility eligibility
) {}
~~~

Application service hoặc query handler trong Sales triển khai port bằng domain model nội bộ. Fulfillment chỉ phụ thuộc vào hợp đồng công khai mà nó được phép sử dụng.

Nếu hai module ở cùng một ứng dụng, port có thể được gọi qua module API. Nếu chúng là hai service độc lập, hợp đồng có thể được công bố qua HTTP hoặc event. Trong cả hai trường hợp, consumer không import OrderEntity.

Không nên đặt port ở package persistence chỉ vì implementation đang đọc database. Port thuộc về consumer hoặc application boundary thể hiện nhu cầu nghiệp vụ.

## 7. Ánh xạ entity sang hợp đồng tại boundary

Sales chịu trách nhiệm chuyển entity nội bộ thành dữ liệu công khai:

~~~java
final class OrderFulfillmentMapper {
    FulfillmentOrderDetails toDetails(Order order) {
        List<ShipmentItem> items = order.lines().stream()
            .map(line -> new ShipmentItem(
                line.productId().value(),
                line.productNameAtPurchase(),
                line.quantity().value()
            ))
            .toList();

        return new FulfillmentOrderDetails(
            order.id(),
            ShippingAddressSnapshot.from(order.shippingAddress()),
            items,
            eligibilityOf(order)
        );
    }

    private FulfillmentEligibility eligibilityOf(Order order) {
        if (order.paymentState().isSettled()) {
            return FulfillmentEligibility.ELIGIBLE;
        }
        return FulfillmentEligibility.NOT_READY;
    }
}
~~~

Mapper là nơi chuyển từ cấu trúc nội bộ sang contract. Nếu Sales đổi OrderEntity thành nhiều bảng, đổi ORM hoặc đổi cách biểu diễn địa chỉ, mapper có thể thay đổi trong khi hợp đồng FulfillmentDetails vẫn ổn định.

Không nên đặt mapper ở Fulfillment rồi buộc consumer hiểu entity của Sales. Owner của dữ liệu nội bộ phải kiểm soát cách dữ liệu được công bố.

## 8. Loại bỏ quyền ghi chéo module

Entity dùng chung thường tạo ra cám dỗ để module consumer sửa trực tiếp một phần trạng thái.

Ví dụ không nên giữ:

~~~java
OrderEntity order = orders.findById(id).orElseThrow();
order.setFulfillmentStatus("PACKED");
orders.save(order);
~~~

Fulfillment đang thay đổi entity do Sales sở hữu. Điều này khiến hai module cùng có quyền ghi và khó xác định ai chịu trách nhiệm với invariant.

Thay vào đó, Fulfillment sở hữu trạng thái riêng:

~~~java
public final class Shipment {
    private final ShipmentId id;
    private final OrderId orderId;
    private ShipmentStatus status;

    public void markPacked() {
        if (status != ShipmentStatus.PREPARING) {
            throw new IllegalStateException(
                "Shipment must be preparing before packing"
            );
        }
        status = ShipmentStatus.PACKED;
    }
}
~~~

Khi shipment được đóng gói, Fulfillment có thể phát event ShipmentPacked. Sales hoặc module khác cần biết thì tiêu thụ event và cập nhật read model của mình theo hợp đồng đã công bố.

Một module sở hữu trạng thái và invariant của nó. Consumer khác yêu cầu hành động qua command hoặc nhận thông báo qua event, không sửa object nội bộ của owner.

## 9. Không truyền entity qua API hoặc message

Nếu entity được serialize trực tiếp thành JSON, thay đổi nội bộ có thể vô tình trở thành thay đổi API.

Các rủi ro:

- Trường mới tự động xuất hiện trong response.
- Quan hệ ORM gây vòng tham chiếu hoặc payload lớn.
- Lazy loading kích hoạt query ngoài dự kiến.
- Trường nội bộ hoặc dữ liệu nhạy cảm bị lộ.
- Consumer phụ thuộc vào tên field hoặc cấu trúc persistence.
- Schema API bị thay đổi theo migration database.

Hãy dùng DTO/contract riêng:

~~~java
public record OrderSummaryResponse(
    UUID orderId,
    String orderNumber,
    String orderStatus,
    BigDecimal total,
    String currency
) {}
~~~

Response này phục vụ màn hình tóm tắt đơn hàng. Một consumer khác cần chuẩn bị giao hàng có thể nhận contract khác với địa chỉ và các dòng hàng. Không cần ép một OrderDto khổng lồ phục vụ mọi consumer.

DTO phải phản ánh use case và quyền truy cập. Không đưa trường chỉ vì nó có sẵn trên entity.

## 10. Thu hẹp dữ liệu theo hướng đọc và ghi

Read model và write model có nhu cầu khác nhau.

- **Read:** chỉ trả trường cần hiển thị hoặc ra quyết định.
- **Write:** nhận ý định và dữ liệu cần để thực hiện hành động; không nhận toàn bộ trạng thái có thể ghi tùy ý.

Ví dụ command cập nhật địa chỉ giao hàng:

~~~java
public record ChangeShippingAddressCommand(
    OrderId orderId,
    ShippingAddress newAddress,
    ActorId requestedBy
) {}
~~~

Không nên nhận một OrderEntity đã được consumer sửa rồi lưu lại. Command thể hiện rõ thao tác, còn owner kiểm tra quyền và invariant trước khi cập nhật.

Ví dụ query result cho danh sách:

~~~java
public record OrderListItem(
    OrderId orderId,
    String orderNumber,
    OrderStatusLabel status,
    Money total
) {}
~~~

Không cần trả toàn bộ aggregate cùng mọi relation nếu màn hình chỉ hiển thị bốn trường.

## 11. Xử lý snapshot và dữ liệu có thể thay đổi

Một quyết định quan trọng là consumer cần dữ liệu hiện tại hay snapshot tại thời điểm nghiệp vụ.

Ví dụ, Fulfillment cần địa chỉ giao hàng đúng như khách đã xác nhận khi đặt hàng. Nếu consumer chỉ nhận customerId rồi truy vấn địa chỉ hiện tại, khách đổi địa chỉ sau khi đặt hàng có thể làm shipment được gửi đến địa chỉ mới ngoài ý muốn.

Trong trường hợp này, Sales nên công bố snapshot địa chỉ gắn với đơn hàng. Snapshot có thể bao gồm recipient, địa chỉ, mã vùng và thời điểm xác nhận.

Tương tự, tên sản phẩm tại thời điểm mua có thể cần được giữ lại trong order line để hóa đơn hoặc fulfillment không thay đổi khi Catalog sửa tên sản phẩm.

Không phải mọi dữ liệu đều cần snapshot. Nếu use case cần trạng thái hiện tại, query đến owner có thể phù hợp. Hãy ghi rõ semantics của từng trường:

- Giá trị tại thời điểm nào?
- Ai là source of truth?
- Consumer được phép cache bao lâu?
- Dữ liệu có thể thay đổi sau khi event được phát không?
- Có cần version hoặc timestamp để phát hiện dữ liệu cũ không?

## 12. Bài tập thực hành A: lập bản đồ entity dùng chung

Trong repository hoặc ví dụ lớp học, xác định entity được nhiều module import. Với mỗi consumer, ghi lại:

1. Consumer nào đang import entity?
2. Consumer đọc những trường nào?
3. Consumer có sửa trường nào không?
4. Consumer có phụ thuộc relation, annotation hoặc repository không?
5. Dữ liệu có thể được truyền qua một contract nhỏ hơn không?
6. Owner của từng trường là module nào?

Tạo bảng kiểm kê:

| Consumer | Trường đang đọc | Trường đang ghi | Nhu cầu thực tế | Hợp đồng mới |
|---|---|---|---|---|
| Fulfillment | address, lines, paymentStatus | fulfillmentStatus | Chuẩn bị shipment | FulfillmentOrderDetails |
| Reporting | total, currency, createdAt | Không | Tổng hợp doanh thu | OrderSalesSnapshot |
| Notification | customerEmail, orderNumber | Không | Gửi xác nhận | OrderConfirmationData |

Điền bảng dựa trên code thực tế. Không giả định mọi consumer cần cùng payload.

**Kết quả mong đợi:** có danh sách consumer, dữ liệu tối thiểu và owner rõ ràng cho mỗi hợp đồng.

## 13. Bài tập thực hành B: thay entity bằng contract nhỏ

Chọn một consumer, ví dụ Fulfillment. Thực hiện lần lượt:

1. Tạo contract chỉ chứa orderId, shipping address snapshot, items và eligibility.
2. Định nghĩa kiểu dữ liệu độc lập với ORM.
3. Tạo mapper ở module Sales.
4. Cung cấp query hoặc event để Fulfillment nhận contract.
5. Thay code Fulfillment đang import OrderEntity bằng contract mới.
6. Chuyển fulfillmentStatus vào aggregate riêng của Fulfillment.
7. Xóa dependency persistence không còn cần thiết khỏi module Fulfillment.
8. Chạy build và test của cả hai module.

Không xóa shared entity ngay nếu còn consumer khác đang sử dụng. Trước hết chuyển từng consumer và xác minh không còn dependency cần thiết. Sau khi tất cả consumer đã chuyển, owner mới có thể loại bỏ public exposure cũ.

**Kết quả mong đợi:** Fulfillment không import OrderEntity, CustomerEntity, Spring Data repository hoặc package persistence của Sales.

## 14. Bài tập thực hành C: thu hẹp payload

Giả sử contract ban đầu trả toàn bộ dữ liệu:

~~~json
{
  "id": "O-1042",
  "customer": {
    "id": "C-77",
    "email": "buyer@example.test",
    "phone": "0900000000",
    "internalSegment": "VIP"
  },
  "lines": [
    {
      "productId": "P-12",
      "name": "Desk",
      "quantity": 1,
      "unitPrice": 2500000,
      "supplierCost": 1700000
    }
  ],
  "paymentStatus": "SETTLED",
  "shippingAddress": {
    "recipientName": "Nguyen An",
    "addressLine": "12 Example Street",
    "district": "District 1",
    "city": "Ho Chi Minh City"
  },
  "internalRiskScore": 0.12,
  "createdAt": "2026-12-11T10:00:00Z"
}
~~~

Nếu consumer chỉ cần tạo shipment, payload có thể thu hẹp:

~~~json
{
  "orderId": "O-1042",
  "eligibility": "READY",
  "shippingAddress": {
    "recipientName": "Nguyen An",
    "addressLine": "12 Example Street",
    "district": "District 1",
    "city": "Ho Chi Minh City"
  },
  "items": [
    {
      "productReference": "P-12",
      "displayName": "Desk",
      "quantity": 1
    }
  ]
}
~~~

Payload mới không tiết lộ email, phone, supplier cost hoặc risk score. Nó cũng không yêu cầu Fulfillment diễn giải mọi trạng thái payment của Sales; consumer chỉ nhận kết quả đủ để thực hiện use case.

Hãy ghi rõ vì sao từng trường được giữ hoặc loại bỏ. Nếu một trường bị loại nhưng consumer vẫn cần nó cho một quy tắc nghiệp vụ, contract phải được điều chỉnh. Không thu hẹp payload bằng cách bỏ thông tin bắt buộc hoặc làm mất khả năng giải thích lỗi.

## 15. Bài tập thực hành D: viết contract test

Viết test để bảo vệ dữ liệu được công bố cho Fulfillment.

Ví dụ unit test mapper:

~~~java
@Test
void mapsOnlyFulfillmentDataFromOrder() {
    Order order = sampleOrderWithPrivateCustomerAndPaymentData();

    FulfillmentOrderDetails result =
        new OrderFulfillmentMapper().toDetails(order);

    assertEquals(order.id(), result.orderId());
    assertEquals(order.shippingAddress().recipientName(),
        result.shippingAddress().recipientName());
    assertEquals(1, result.items().size());
    assertEquals(FulfillmentEligibility.ELIGIBLE, result.eligibility());
}
~~~

Nếu contract được phục vụ qua HTTP hoặc event, thêm contract test để xác nhận:

- Tên và kiểu trường công khai.
- Trường bắt buộc và nullable.
- Semantics của eligibility.
- Snapshot địa chỉ và quantity.
- Không vô tình phát thêm dữ liệu nhạy cảm.
- Schema version và quy tắc tương thích.

Test không nên chỉ xác nhận số lượng field. Nó phải kiểm tra các giá trị có ý nghĩa và quyền dữ liệu. Nếu response thay đổi, cần biết consumer nào bị ảnh hưởng.

## 16. Bài tập thực hành E: kiểm tra quyền sở hữu và thay đổi độc lập

Sau refactor, mô phỏng một số thay đổi:

- Sales thay JPA entity thành một nhóm bảng khác.
- Sales đổi tên trường nội bộ của địa chỉ.
- Fulfillment thêm trạng thái LABEL_CREATED.
- Sales thêm trường internalRiskScore.
- Sales thay đổi cách tính total.
- Fulfillment chỉ cần thêm displayName vào shipment item.

Với mỗi thay đổi, xác định:

1. Module nào phải sửa?
2. Hợp đồng công khai có cần thay đổi không?
3. Consumer nào cần build hoặc deploy lại?
4. Có cần migration dữ liệu không?
5. Contract test nào cần chạy?
6. Thay đổi có làm lộ thêm dữ liệu không?

Kết quả tốt là các thay đổi nội bộ của Sales không làm Fulfillment sửa code nếu hợp đồng vẫn đáp ứng nhu cầu. Các thay đổi thật sự ảnh hưởng dữ liệu Fulfillment sử dụng phải đi qua một thay đổi contract có chủ đích.

## 17. Kiểm tra các điều kiện biên

Contract thu hẹp vẫn cần định nghĩa các trường hợp không bình thường:

- Đơn không có dòng hàng.
- Địa chỉ thiếu mã bưu chính.
- Recipient name rỗng.
- Quantity bằng không hoặc âm.
- Order chưa đủ điều kiện giao.
- Product reference không còn tồn tại.
- Event được phát trùng.
- Consumer nhận event cũ hơn trạng thái hiện tại.
- Snapshot có schema version không được hỗ trợ.

Ví dụ, nếu eligibility là NOT_READY, Fulfillment nên biết có thể retry sau hay phải từ chối vĩnh viễn. Một giá trị boolean đơn giản có thể không đủ để diễn tả hai trường hợp.

Có thể dùng kết quả rõ hơn:

~~~java
public enum FulfillmentEligibility {
    READY,
    WAITING_FOR_PAYMENT,
    BLOCKED
}
~~~

Nếu consumer cần biết lý do cụ thể, bổ sung reason code ổn định và được công bố trong contract. Tránh truyền exception class hoặc message nội bộ của Sales.

## 18. Đánh giá kết quả refactor

Sau khi hoàn thành, so sánh trước và sau:

| Tiêu chí | Trước | Sau mong đợi |
|---|---|---|
| Dependency | Fulfillment import OrderEntity | Fulfillment phụ thuộc contract nhỏ |
| Persistence | Consumer biết JPA mapping | Persistence được giữ trong Sales |
| Data exposure | Toàn bộ entity graph | Chỉ payload cần thiết |
| Write ownership | Có thể sửa entity chung | Mỗi module sở hữu trạng thái riêng |
| Change impact | Schema đổi có thể ảnh hưởng consumer | Internal schema đổi không ảnh hưởng contract |
| Testing | Cần persistence model để test consumer | Fake contract và boundary test |
| Release | Có thể phải nâng version shared model | Module thay đổi độc lập khi contract giữ nguyên |

Không đánh giá thành công chỉ bằng việc số import giảm. Kiểm tra payload, ownership, contract và lịch sử thay đổi. Nếu consumer vẫn phải hiểu các trường nội bộ hoặc phải deploy cùng owner khi implementation đổi, ranh giới chưa được thu hẹp đủ.

## 19. Sai lầm thường gặp trong bài thực hành

**Đổi tên entity thành DTO nhưng giữ nguyên mọi trường.** Consumer vẫn biết toàn bộ model và coupling không giảm. Thu hẹp theo use case.

**Tạo một DTO khổng lồ cho mọi consumer.** Các module tiếp tục phụ thuộc vào trường không cần thiết. Dùng contract theo mục đích đọc/ghi.

**Để consumer tự truy cập repository của owner.** Persistence coupling vẫn tồn tại. Cung cấp port, API hoặc event do owner quản lý.

**Cho consumer sửa entity hoặc trạng thái của module khác.** Quyền sở hữu bị chia sẻ. Dùng command hoặc event và để owner quyết định thay đổi.

**Loại bỏ entity trước khi chuyển hết consumer.** Các module còn lại bị hỏng. Chuyển từng consumer, xác minh rồi mới gỡ public model cũ.

**Truyền ID rồi bắt consumer truy vấn nhiều lần.** Có thể tạo runtime coupling, N+1 request và snapshot không nhất quán. Chọn query result hoặc event chứa đúng snapshot cần thiết.

**Đưa quá nhiều dữ liệu vào event để tránh truy vấn.** Event trở thành bản sao entity và khó version hóa. Chỉ công bố dữ liệu consumer cần.

**Bỏ trường nhưng không xác định semantics thay thế.** Consumer có thể hiểu sai trạng thái hoặc dữ liệu. Dùng enum/reason code có nghĩa rõ và contract test.

**Chỉ kiểm tra schema mà không kiểm tra quyền dữ liệu.** Trường nhạy cảm có thể bị phát ra ngoài. Test payload thực tế và review data classification.

**Tách DTO nhưng vẫn dùng chung enum hoặc ORM type.** Coupling vẫn còn ở kiểu dữ liệu. Chỉ chia sẻ type khi semantics và ownership thực sự chung.

## 20. Bàn giao kết quả bài thực hành

Khi hoàn thành bài tập, hãy chuẩn bị các đầu ra sau:

- Sơ đồ trước/sau thể hiện module owner, consumer và contract.
- Bảng kiểm kê entity dùng chung và các trường consumer thực sự sử dụng.
- Port hoặc API contract mới với payload tối thiểu.
- Mapper ở module sở hữu dữ liệu.
- Consumer đã được chuyển khỏi entity dùng chung.
- Trạng thái ghi thuộc module owner được giữ riêng.
- Unit test và contract test bảo vệ mapping, semantics và payload.
- Kết quả build/test của các module bị ảnh hưởng.
- Ghi chú migration cho consumer chưa thể chuyển ngay.

Tiêu chí hoàn thành:

1. Consumer không import entity hoặc repository nội bộ của module owner.
2. Payload chỉ chứa dữ liệu cần cho use case và không lộ trường không liên quan.
3. Owner giữ quyền kiểm tra invariant và cập nhật trạng thái của mình.
4. Contract không phụ thuộc ORM hoặc schema nội bộ.
5. Test xác nhận dữ liệu và semantics được ánh xạ đúng.
6. Các consumer còn lại được kiểm kê trước khi loại bỏ shared entity.
7. Thay đổi nội bộ của owner không buộc consumer sửa khi contract vẫn ổn định.

## Kết luận

Thu hẹp dữ liệu qua ranh giới bắt đầu bằng việc xác định consumer thực sự cần gì và module nào sở hữu từng phần dữ liệu. Thay entity dùng chung bằng command, query result hoặc event nhỏ giúp giữ persistence model và invariant trong module owner, đồng thời giảm lượng thông tin consumer phải biết. Mapper và adapter chịu trách nhiệm chuyển đổi; contract test bảo vệ payload và semantics. Thực hiện refactor từng consumer, kiểm tra quyền ghi và dữ liệu nhạy cảm, rồi mới loại bỏ model dùng chung cũ. Một ranh giới tốt giúp mỗi module thay đổi cấu trúc nội bộ mà không kéo các consumer thay đổi theo khi nhu cầu nghiệp vụ của họ vẫn giữ nguyên.
