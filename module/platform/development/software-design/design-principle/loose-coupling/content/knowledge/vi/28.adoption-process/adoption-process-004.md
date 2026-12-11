# Thiết kế hợp đồng nhỏ và mô tả giả định hành vi

Một interface ngắn chưa chắc đã là một hợp đồng rõ ràng. Chữ ký phương thức có thể cho biết tên thao tác và kiểu dữ liệu, nhưng thường không nói hết điều caller phải bảo đảm, điều provider cam kết, các lỗi có thể xảy ra, thời điểm dữ liệu được đọc, hay liệu thao tác có an toàn khi được gọi lại.

Ví dụ, một phương thức giữ hàng có chữ ký như sau:

~~~java
Reservation reserve(OrderId orderId, List<OrderLine> lines);
~~~

Chữ ký không trả lời được nhiều câu hỏi quan trọng: gọi hai lần có tạo hai reservation không; số lượng tồn được kiểm tra tại thời điểm nào; kết quả có hết hạn không; khi timeout thì reservation có thể đã được tạo chưa; danh sách dòng hàng có được phép rỗng không; ai chịu trách nhiệm giải phóng reservation; và lỗi hết hàng khác lỗi hệ thống như thế nào.

Nếu consumer và provider tự hiểu những điều này theo cách khác nhau, hai thành phần có thể biên dịch và chạy riêng nhưng vẫn cộng tác sai. Phụ thuộc ngầm khiến thay đổi ở một bên lan sang bên kia và làm giảm lợi ích của liên kết lỏng.

**Hợp đồng nhỏ** tập trung vào một capability mà consumer thực sự cần, sử dụng kiểu dữ liệu có ngữ nghĩa và tránh làm lộ cấu trúc nội bộ. **Mô tả giả định hành vi** ghi rõ các điều kiện và cam kết đi kèm capability đó. Một hợp đồng tốt vừa đủ nhỏ để thay implementation độc lập, vừa đủ rõ để các implementation khác nhau có thể thay thế nhau mà không làm consumer phải đổi cách sử dụng.

Bài học này trình bày cách tìm đúng ranh giới, viết hợp đồng cho một thao tác nghiệp vụ, mô tả precondition và postcondition, làm rõ lỗi và thời gian, kiểm tra khả năng thay thế, rồi áp dụng dần vào một hệ thống hiện hữu.

## 1. Hợp đồng gồm chữ ký và hành vi

Có thể xem hợp đồng cộng tác gồm bốn phần:

1. **Hình dạng:** tên thao tác, request, response và kiểu dữ liệu.
2. **Điều kiện sử dụng:** dữ liệu đầu vào hợp lệ, quyền truy cập và trạng thái cần có.
3. **Cam kết:** kết quả, side effect và invariant mà provider bảo đảm.
4. **Ngữ nghĩa vận hành:** lỗi, timeout, retry, idempotency, thứ tự, consistency và lifecycle.

Ví dụ, interface sau mới chỉ mô tả hình dạng:

~~~java
public interface InventoryPort {
    ReservationResult reserve(ReserveStockCommand command);
}
~~~

Consumer chưa biết reserve có giữ hàng ngay hay chỉ tạo yêu cầu; reservation có hiệu lực trong bao lâu; lệnh trùng được xử lý thế nào; và lỗi mạng được biểu diễn ra sao.

Một mô tả hợp đồng đầy đủ hơn có thể là:

| Thành phần | Nội dung cần thống nhất |
|---|---|
| Mục đích | Giữ một lượng hàng cho một đơn trong khoảng thời gian xác định |
| Đầu vào | Reservation ID, Order ID, danh sách SKU và số lượng, idempotency key |
| Tiền điều kiện | Danh sách không rỗng; số lượng mỗi dòng dương; caller được phép yêu cầu giữ hàng |
| Thành công | Trả reservation ID, thời điểm hết hạn và các dòng đã giữ |
| Từ chối nghiệp vụ | Hết hàng, SKU không hỗ trợ hoặc yêu cầu không hợp lệ |
| Chưa xác định | Timeout khi không thể biết thao tác đã được ghi nhận hay chưa |
| Idempotency | Cùng key và cùng payload không tạo reservation thứ hai |
| Side effect | Lượng khả dụng giảm hoặc được đánh dấu đã giữ |
| Thời hạn | Reservation hết hiệu lực tại thời điểm expiry được trả về |
| Quyền sở hữu | Inventory sở hữu reservation và quyết định cách giải phóng |
| Quan sát | Có thể tra cứu trạng thái theo reservation ID hoặc operation key |

Bảng này làm lộ các giả định mà chữ ký không thể diễn đạt. Không phải hợp đồng nào cũng cần tất cả các mục; hãy chọn những mục có ảnh hưởng đến cách consumer gọi và xử lý kết quả.

## 2. Bắt đầu từ nhu cầu của consumer

Hợp đồng nên được thiết kế từ công việc consumer cần hoàn thành. Đừng bắt đầu bằng việc sao chép class hoặc API của provider.

Giả sử Checkout cần giữ hàng trước khi thanh toán. Checkout cần biết:

- Yêu cầu giữ hàng có được chấp thuận không.
- Reservation ID nào được tạo.
- Khi nào reservation hết hạn.
- Nếu hết hàng thì có thể báo cho người dùng.
- Nếu kết quả chưa xác định thì phải đối soát hay thử lại.

Checkout không cần biết Inventory lưu stock trong bảng nào, dùng Redis hay database, có class repository nào, hoặc thuật toán phân bổ kho hoạt động ra sao.

Một contract hướng theo consumer:

~~~java
public interface StockReservation {
    ReservationResult reserve(ReserveStockCommand command);

    ReservationStatus findStatus(ReservationId reservationId);

    void release(
            ReservationId reservationId,
            ReleaseReason reason);
}
~~~

Nếu use case hiện tại không cần tra cứu trạng thái hoặc giải phóng, đừng thêm những thao tác này chỉ vì provider có sẵn. Một interface nhỏ có thể chỉ chứa reserve; các capability khác có thể nằm trong port riêng nếu có consumer và vòng đời riêng.

Hãy hỏi:

- Consumer đang cố hoàn thành việc gì?
- Nó cần dữ liệu nào để quyết định bước tiếp theo?
- Nó cần yêu cầu hành động hay chỉ cần đọc trạng thái?
- Những trường nào chỉ là chi tiết của provider?
- Khi provider thay implementation, điều gì consumer cần giữ nguyên?

Hợp đồng nhỏ không có nghĩa là một interface chỉ có một phương thức trong mọi trường hợp. Nó có nghĩa các phương thức trong hợp đồng cùng phục vụ một capability gắn kết và cùng có lý do thay đổi.

## 3. Không đưa mô hình nội bộ của provider vào contract

Một cách thiết kế dễ tạo liên kết chặt là công bố trực tiếp entity hoặc DTO của provider:

~~~java
public interface CheckoutInventory {
    InventoryReservationEntity reserve(
            OrderJpaEntity order);
}
~~~

Consumer phải biết entity JPA và mô hình persistence của Inventory. Nếu provider thay schema, ORM hoặc cách biểu diễn reservation, consumer cũng phải sửa.

Thay bằng kiểu contract riêng:

~~~java
public record RequestedStock(
        Sku sku,
        int quantity) {
}

public record ReserveStockCommand(
        ReservationId reservationId,
        OrderId orderId,
        List<RequestedStock> items,
        String idempotencyKey) {
}

public sealed interface ReservationResult {
    record Reserved(
            ReservationId reservationId,
            Instant expiresAt) implements ReservationResult {}

    record Rejected(
            ReservationRejection reason) implements ReservationResult {}

    record OutcomeUnknown(
            String operationKey) implements ReservationResult {}
}
~~~

Adapter chuyển từ contract sang model nội bộ hoặc model của hệ thống ngoài. Provider vẫn sở hữu entity và persistence model; consumer chỉ phụ thuộc vào các kiểu được công bố.

Không cần tạo một lớp mapping cho mọi trường hợp đơn giản. Nhưng khi kiểu dữ liệu đi qua ranh giới module hoặc process, cần có điểm chuyển đổi rõ ràng để tránh rò rỉ chi tiết triển khai.

## 4. Đặt tên contract theo ý nghĩa nghiệp vụ

Tên chung chung làm người đọc phải đoán:

~~~java
Object execute(Map<String, Object> data);
~~~

Tên theo capability giúp thể hiện ý định:

~~~java
ReservationResult reserve(ReserveStockCommand command);
~~~

Tương tự:

- Dùng AuthorizePayment thay vì process.
- Dùng FindOrderSummary thay vì getData.
- Dùng PublishOrderShipped thay vì send.
- Dùng ReleaseReservation thay vì update.
- Dùng CalculateShippingQuote thay vì executeRule.

Tên cần mô tả điều caller yêu cầu, không cần phơi bày thuật toán của provider. Tránh đặt tên theo công nghệ như RedisReservation hoặc PartnerXOrderLookup nếu đó là implementation cụ thể.

Kiểu request/result cũng nên mang ngữ nghĩa. Nếu một trường là số tiền, hãy thể hiện currency và đơn vị. Nếu một giá trị là định danh, hãy phân biệt OrderId với ReservationId. Nếu kết quả có nhiều trạng thái, hãy dùng kiểu có tên thay vì một boolean mơ hồ.

## 5. Mô tả tiền điều kiện và trách nhiệm của caller

Tiền điều kiện (*precondition*) là điều kiện phải đúng trước khi provider thực hiện thao tác. Một số điều kiện có thể được biểu diễn bằng kiểu và validation; một số khác cần mô tả trong tài liệu hoặc schema.

Với thao tác giữ hàng, tiền điều kiện có thể gồm:

- Request có ít nhất một dòng hàng.
- Mỗi SKU có định dạng hợp lệ.
- Quantity lớn hơn 0.
- Order ID và Reservation ID hợp lệ.
- Idempotency key không rỗng.
- Caller có quyền yêu cầu giữ hàng cho đơn đó.
- Yêu cầu được gửi trong thời hạn nghiệp vụ cho phép.

Hãy phân loại điều kiện:

| Loại | Ví dụ | Nơi kiểm tra |
|---|---|---|
| Cấu trúc | Danh sách không null, có ít nhất một phần tử | Constructor/validation tại boundary |
| Miền giá trị | Quantity dương, SKU hợp lệ | Value object hoặc provider |
| Quyền truy cập | Caller được phép thao tác trên đơn | Authentication/authorization boundary |
| Trạng thái nghiệp vụ | Đơn được phép giữ hàng | Owner của trạng thái đơn hoặc workflow |
| Điều kiện tài nguyên | Có đủ tồn kho khả dụng | Inventory provider |

Không chuyển mọi validation sang consumer. Provider vẫn phải xác thực đầu vào và bảo vệ invariant vì request có thể đến từ nhiều consumer khác nhau. Consumer chịu trách nhiệm gửi request đúng cấu trúc và xử lý các kết quả đã công bố.

Tránh viết precondition quá rộng như "caller phải bảo đảm mọi dữ liệu đúng". Mỗi điều kiện nên cụ thể, có thể kiểm tra và có owner rõ ràng.

## 6. Mô tả postcondition và invariant

Postcondition là điều provider cam kết sau khi thao tác hoàn tất theo một nhánh kết quả. Invariant là điều phải luôn đúng đối với trạng thái mà provider sở hữu.

Với reserve:

- Nếu trả về Reserved, reservation được ghi nhận theo chính sách của Inventory.
- Mỗi dòng được giữ có số lượng không vượt quá số lượng yêu cầu.
- Tổng số lượng đã giữ không làm lượng tồn khả dụng âm.
- Reservation ID có thể được dùng để tra cứu và giải phóng.
- Thời điểm hết hạn được xác định rõ.
- Nếu trả về Rejected, không có reservation mới nào được tạo bởi thao tác đó.
- Nếu trả về OutcomeUnknown, consumer không được giả định rằng side effect chưa xảy ra.

Inventory phải tự bảo vệ invariant tồn kho. Workflow không được đọc bảng stock rồi tự trừ số lượng để thay Inventory.

Một postcondition tốt có thể được kiểm tra bằng test. Nếu câu mô tả quá mơ hồ, chẳng hạn "hệ thống xử lý hợp lý", hãy viết lại thành trạng thái hoặc kết quả quan sát được.

## 7. Phân biệt kết quả nghiệp vụ, lỗi kỹ thuật và kết quả chưa xác định

Không nên gộp mọi tình huống vào null, false hoặc một exception chung.

Với reservation, có thể phân biệt:

~~~java
public sealed interface ReservationResult {
    record Reserved(
            ReservationId id,
            Instant expiresAt) implements ReservationResult {}

    record Rejected(
            ReservationRejection reason) implements ReservationResult {}

    record OutcomeUnknown(
            String operationKey) implements ReservationResult {}
}
~~~

Ý nghĩa:

- Reserved: provider xác nhận thao tác thành công.
- Rejected: provider xác nhận không thể thực hiện theo quy tắc nghiệp vụ.
- OutcomeUnknown: caller không thể xác định thao tác đã được ghi nhận hay chưa, thường do timeout hoặc mất kết nối sau khi gửi request.

Lỗi kỹ thuật như lỗi cấu hình hoặc lỗi lập trình có thể được biểu diễn bằng exception theo chính sách của ứng dụng. Hợp đồng cần nêu rõ exception nào có thể xuất hiện và consumer nên làm gì.

Không biến timeout thành Rejected nếu provider có thể đã tạo reservation. Làm vậy có thể khiến workflow bỏ qua reservation thật hoặc tạo thao tác trùng. Kết quả chưa xác định cần tra cứu hoặc retry với cùng idempotency key.

## 8. Mô tả idempotency và retry

Idempotency là cam kết rằng lặp lại cùng một yêu cầu logic không tạo thêm side effect ngoài ý muốn.

Một contract cần nói rõ:

- Thao tác có idempotent không?
- Key do caller tạo hay provider cấp?
- Key được giữ trong bao lâu?
- Cùng key nhưng payload khác được xử lý thế nào?
- Retry có trả lại kết quả cũ hay thực hiện lại?
- Consumer có thể tra cứu trạng thái bằng key không?

Ví dụ, cùng reservation ID và idempotency key với cùng request có thể trả lại cùng reservation. Nếu key đó được gửi với danh sách hàng khác, provider nên từ chối vì payload không khớp.

~~~java
ReservationResult first = inventory.reserve(command);
ReservationResult retry = inventory.reserve(command);

assertEquals(first, retry);
~~~

Đây là ý tưởng kiểm thử; contract cụ thể cần định nghĩa điều gì được coi là cùng một request và thời gian lưu key. Không nên mặc định mọi thao tác đều idempotent. Ví dụ, một lệnh gửi email hoặc ghi nhận một giao dịch mới có thể tạo side effect mỗi lần nếu không có cơ chế deduplication.

Retry policy cũng cần phân biệt lỗi có thể thử lại, lỗi nghiệp vụ không nên thử lại và outcome unknown cần đối soát. Đừng đặt retry tùy tiện ở cả consumer, adapter và HTTP client vì có thể nhân số lần gọi.

## 9. Làm rõ thời gian, freshness và expiration

Một contract nên mô tả dữ liệu phản ánh thời điểm nào và có hiệu lực trong bao lâu.

Với reservation:

- expiresAt là thời điểm tuyệt đối hay thời lượng kể từ lúc tạo?
- Reservation hết hạn được tự động giải phóng hay cần job?
- Consumer có thể dùng reservation sau thời điểm hết hạn không?
- Đồng hồ nào là nguồn chuẩn?
- Nếu response đến muộn, consumer xử lý thế nào?
- Một reservation có thể được gia hạn không?

Dùng Instant cho mốc thời gian tuyệt đối và Duration cho khoảng thời gian. Không dùng số nguyên không tên nếu đơn vị có thể bị hiểu sai.

Ví dụ:

~~~java
public record Reservation(
        ReservationId id,
        Instant createdAt,
        Instant expiresAt) {
}
~~~

Nếu consumer cần trạng thái mới nhất, cung cấp query contract riêng. Nếu consumer cần snapshot tại thời điểm thao tác, trả về dữ liệu snapshot trong kết quả. Đừng để consumer tự đoán rằng một object trả về luôn phản ánh trạng thái hiện tại.

## 10. Mô tả consistency và thứ tự quan sát

Hai thành phần có thể hiểu khác nhau về thời điểm dữ liệu trở nên nhìn thấy được.

Một số câu hỏi cần được trả lời:

- Sau khi reserve trả về Reserved, query status có nhìn thấy reservation ngay không?
- Một event được phát trước hay sau khi transaction commit?
- Consumer có thể nhận event trùng hoặc sai thứ tự không?
- Có độ trễ giữa write model và read model không?
- Một query có trả snapshot nhất quán hay dữ liệu từ nhiều thời điểm?
- Nếu có eventual consistency, thời gian hội tụ dự kiến là bao lâu?

Ví dụ contract:

| Cam kết | Mô tả |
|---|---|
| Write visibility | Khi reserve trả Reserved, reservation đã được commit ở Inventory |
| Read visibility | Query status có thể trễ tối đa theo SLA đã công bố nếu dùng read replica |
| Event order | Event của cùng reservation có sequence/version để consumer phát hiện thứ tự |
| Duplicate delivery | Consumer phải xử lý event theo event ID và idempotently |
| Failure | Nếu không thể bảo đảm commit, provider không trả Reserved |

Không cần cam kết strong consistency nếu hệ thống không thể cung cấp. Điều quan trọng là mô tả đúng mức nhất quán mà consumer có thể dựa vào.

## 11. Mô tả concurrency và quyền sở hữu dữ liệu

Hợp đồng cũng cần nói rõ cách xử lý hai request đồng thời trên cùng tài nguyên.

Ví dụ, hai checkout cùng yêu cầu giữ đơn vị cuối cùng của một SKU. Inventory phải bảo đảm không cấp reservation vượt tồn kho. Consumer không thể tự bảo vệ invariant bằng cách đọc stock trước rồi gọi reserve sau, vì giữa hai thao tác có thể có request khác.

Provider cần thực hiện kiểm tra và ghi nhận reservation theo cơ chế nguyên tử phù hợp với storage của nó. Contract nên mô tả kết quả có thể xảy ra: một request được chấp thuận, request còn lại bị từ chối hoặc nhận trạng thái chờ.

Các câu hỏi cần ghi:

- Có hỗ trợ concurrent requests không?
- Cùng reservation ID được xử lý như một thao tác hay hai thao tác?
- Nếu hai request cập nhật cùng một version, một request có bị conflict không?
- Provider có bảo đảm thứ tự theo key không?
- Consumer có được phép giữ object mutable sau khi lời gọi kết thúc không?

Không đưa cơ chế lock hoặc transaction nội bộ vào contract nếu consumer không cần biết. Hãy mô tả guarantee quan sát được, ví dụ "không có hai reservation đang hiệu lực vượt tổng lượng tồn khả dụng".

## 12. Mô tả side effect và ownership

Một thao tác có thể làm nhiều việc ngoài giá trị trả về. Hãy công bố các side effect ảnh hưởng đến consumer:

- Có tạo hoặc cập nhật dữ liệu không?
- Có phát event không?
- Có gửi request đến provider bên ngoài không?
- Có trừ quota hoặc tính phí không?
- Có giữ tài nguyên cho đến expiration không?
- Có thể để lại trạng thái cần bù trừ không?

Đồng thời, xác định owner:

- Inventory sở hữu Reservation và quyết định trạng thái của nó.
- Checkout sở hữu tiến độ của quy trình checkout.
- Order sở hữu trạng thái và invariant của Order.
- Payment sở hữu trạng thái giao dịch thanh toán.

Workflow có thể yêu cầu release reservation, nhưng không được tự sửa bảng reservation. Consumer có thể nhận ReservationId, nhưng không được coi đó là quyền sở hữu object nội bộ.

Nếu side effect cần bù trừ, contract cần mô tả hành động bù trừ và những kết quả có thể xảy ra. Compensation là một hành động nghiệp vụ riêng; nó cũng có thể thất bại hoặc chưa xác định.

## 13. Giữ hợp đồng nhỏ mà không tạo API quá chatty

Một contract quá rộng làm consumer phụ thuộc vào nhiều chi tiết. Nhưng contract quá nhỏ có thể buộc consumer gọi nhiều lần để hoàn thành một nhu cầu đơn giản.

Ví dụ quá chatty:

~~~java
ReservationId createReservation(OrderId orderId);
void addReservationItem(ReservationId id, Sku sku, int quantity);
void addReservationItem(ReservationId id, Sku sku, int quantity);
void activateReservation(ReservationId id);
~~~

Consumer phải biết trình tự gọi và có thể để lại reservation dở dang nếu một bước thất bại.

Nếu nghiệp vụ là giữ toàn bộ danh sách hàng như một thao tác, hãy cung cấp một command có ý nghĩa:

~~~java
ReservationResult reserve(ReserveStockCommand command);
~~~

Ngược lại, đừng tạo một interface InventoryService với hàng chục phương thức không liên quan như reserve, updateCatalog, calculateTax, createShipment và exportReport. Chia theo capability và owner.

Hợp đồng nhỏ là cohesive, không phải càng ít method càng tốt. Một operation có thể bao gồm nhiều trường vì chúng cùng diễn tả một yêu cầu nghiệp vụ. Đừng chia request thành các lời gọi nhỏ nếu điều đó làm lộ trình tự nội bộ hoặc tạo trạng thái trung gian khó phục hồi.

## 14. Viết behavioral contract có thể kiểm thử

Mô tả hành vi nên chuyển thành test. Ví dụ, contract cho reserve có các tình huống:

| Tình huống | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Hàng đủ | Request hợp lệ, lượng khả dụng đủ | Reserved với ID và expiresAt |
| Hàng thiếu | Request hợp lệ, lượng khả dụng không đủ | Rejected với lý do hết hàng |
| Request rỗng | Không có item | Validation failure theo contract |
| Số lượng không hợp lệ | Quantity bằng 0 hoặc âm | Validation failure |
| Gửi lại cùng key | Cùng key và payload | Trả cùng kết quả, không tạo reservation mới |
| Cùng key, payload khác | Key cũ nhưng số lượng khác | Conflict/rejection |
| Timeout sau khi gửi | Không biết provider đã commit chưa | OutcomeUnknown hoặc lỗi có semantics tương đương |
| Hai request đồng thời | Cùng SKU cuối cùng | Không cấp vượt tồn |
| Release hai lần | Cùng reservation và reason | Kết quả idempotent theo contract |
| Reservation hết hạn | Query sau expiresAt | Trạng thái expired theo chính sách |

Có thể tạo contract test dùng chung cho mọi implementation:

~~~java
abstract class StockReservationContractTest {
    protected abstract StockReservation createPort();

    @Test
    void reservationHasValidExpiry() {
        ReservationResult result =
                createPort().reserve(validCommand());

        ReservationResult.Reserved reserved =
                assertInstanceOf(
                        ReservationResult.Reserved.class,
                        result);

        assertTrue(reserved.expiresAt().isAfter(Instant.now()));
    }

    @Test
    void repeatedCommandDoesNotCreateAnotherReservation() {
        StockReservation port = createPort();
        ReserveStockCommand command = validCommand();

        ReservationResult first = port.reserve(command);
        ReservationResult second = port.reserve(command);

        assertEquals(first, second);
    }
}
~~~

Test thực tế cần cố định clock hoặc dùng clock injection để tránh phụ thuộc vào thời điểm chạy. Với contract test của adapter, cung cấp fixture và environment phù hợp. Không nên chạy test concurrency hoặc integration với database production.

Contract test giúp phát hiện implementation vi phạm guarantee chung. Nó không thay thế test riêng cho mapping, timeout, transaction hoặc giao thức của adapter.

## 15. Phân biệt guarantee, assumption và policy

Từ "giả định" dễ bị dùng mơ hồ. Khi viết contract, hãy phân biệt:

- **Caller obligation:** điều caller phải làm, chẳng hạn cung cấp idempotency key ổn định khi retry.
- **Provider guarantee:** điều provider cam kết, chẳng hạn cùng key và payload không tạo reservation trùng.
- **Environmental assumption:** điều hệ thống giả định về môi trường, chẳng hạn clock được đồng bộ trong giới hạn đã định.
- **Business policy:** quyết định nghiệp vụ có thể thay đổi theo sản phẩm, chẳng hạn thời hạn giữ hàng là 15 phút.
- **Operational target:** mục tiêu vận hành, chẳng hạn p95 response dưới 300 ms; đây không phải bảo đảm tuyệt đối nếu chưa được định nghĩa thành SLA.

Có thể ghi vào contract như sau:

| Loại | Nội dung | Cách kiểm tra/giám sát |
|---|---|---|
| Caller obligation | Retry dùng cùng operation key và payload | Unit/contract test ở consumer |
| Provider guarantee | Không tạo reservation trùng cho cùng key | Contract test và database integration |
| Environmental assumption | Clock lệch không quá ngưỡng được vận hành chấp nhận | Monitoring và hạ tầng |
| Business policy | Reservation mặc định có thời hạn 15 phút | Unit test policy và cấu hình |
| Operational target | p95 latency mục tiêu 300 ms | Metrics và load test |

Đừng ghi một assumption như thể đó là guarantee. Nếu consumer dựa vào một điều để hoạt động đúng, hãy xác định ai chịu trách nhiệm bảo đảm điều đó. Nếu không có owner, đây là rủi ro cần xử lý.

## 16. Quản lý version và thay đổi hợp đồng

Một contract rõ vẫn có thể thay đổi. Hãy phân loại thay đổi theo ảnh hưởng đến consumer:

| Thay đổi | Rủi ro | Cách tiếp cận |
|---|---|---|
| Thêm trường tùy chọn | Có thể tương thích nếu parser bỏ qua field lạ | Kiểm tra schema compatibility |
| Thêm giá trị enum | Consumer cũ có thể không xử lý | Có nhánh unknown/fallback rõ |
| Đổi tên trường | Thường phá consumer | Version hoặc giai đoạn alias/deprecation |
| Đổi đơn vị | Có thể gây lỗi nghiệp vụ nghiêm trọng | Field/version mới và migration |
| Đổi semantics timeout | Consumer có thể retry sai | Công bố thay đổi hành vi và test |
| Thay guarantee idempotency | Có thể tạo side effect trùng | Xem là thay đổi breaking |
| Xóa operation | Consumer đang dùng sẽ lỗi | Deprecation và kế hoạch loại bỏ |

Với API hoặc event phân tán, cần version schema và chính sách compatibility. Với interface nội bộ trong cùng codebase, compile-time có thể phát hiện nhiều thay đổi nhưng không phát hiện thay đổi semantics. Contract test và review consumer vẫn cần thiết.

Không nên version mọi thay đổi nhỏ. Hãy version khi consumer cần hỗ trợ song song hợp đồng cũ/mới hoặc khi thay đổi không tương thích. Với thay đổi tương thích, mở rộng contract theo quy tắc rõ và kiểm thử consumer cũ.

## 17. Ví dụ hoàn chỉnh: hợp đồng giữ tồn kho

Một hợp đồng tương đối đầy đủ có thể được mô tả như sau.

~~~java
public interface StockReservation {
    ReservationResult reserve(ReserveStockCommand command);

    ReservationStatus status(ReservationId reservationId);

    ReleaseResult release(
            ReservationId reservationId,
            ReleaseReason reason);
}
~~~

**Mục đích:** giữ số lượng hàng cho một đơn trong thời hạn reservation.

**Caller obligations:**

- Gửi ít nhất một dòng hàng.
- Mỗi quantity là số nguyên dương.
- Gửi reservation ID và idempotency key ổn định cho một thao tác logic.
- Không dùng reservation đã hết hạn để tiếp tục thanh toán.

**Provider guarantees:**

- Không giữ vượt lượng tồn khả dụng.
- Cùng key và cùng payload không tạo reservation trùng.
- Trả về reservation ID và expiresAt khi thành công.
- Từ chối request không hợp lệ hoặc không đủ hàng theo kết quả nghiệp vụ đã định nghĩa.
- Không trả Reserved trước khi trạng thái reservation được ghi nhận theo guarantee đã công bố.

**Failure semantics:**

- Rejected biểu thị thất bại nghiệp vụ đã xác định.
- OutcomeUnknown biểu thị chưa thể biết thao tác đã được commit hay chưa.
- Lỗi kỹ thuật được ánh xạ theo danh sách lỗi hoặc exception đã công bố.
- Consumer dùng cùng key để retry hoặc query status trước khi tạo thao tác mới.

**Ownership:**

- Inventory sở hữu reservation, expiry và release.
- Checkout sở hữu tiến độ của quy trình checkout.
- Order sở hữu trạng thái đơn.
- Không consumer nào sửa trực tiếp persistence model của Inventory.

**Testing:**

- Unit test cho policy và validation.
- Contract test cho idempotency, expiry và result semantics.
- Integration test cho transaction và concurrent reservation.
- Adapter test cho database hoặc provider bên ngoài.

Mô tả này đủ để hai implementation khác nhau cùng thực hiện contract mà consumer không cần biết implementation nào đang được dùng.

## 18. Quy trình áp dụng hợp đồng nhỏ trong hệ thống hiện hữu

Khi một dependency hiện tại có interface rộng hoặc hành vi ngầm, hãy chuyển đổi theo từng bước:

1. **Chọn một consumer cụ thể:** bắt đầu từ một use case đang phụ thuộc vào provider.
2. **Quan sát cách dùng:** tìm phương thức được gọi, trường được đọc, side effect và lỗi mà consumer xử lý.
3. **Phân loại quyền sở hữu:** xác định dữ liệu và invariant nào thuộc provider, dữ liệu nào thuộc consumer.
4. **Viết capability:** mô tả một hành động hoặc query mà consumer cần.
5. **Thiết kế request/result:** dùng kiểu có ngữ nghĩa và chỉ chứa dữ liệu cần thiết.
6. **Ghi behavioral assumptions:** precondition, postcondition, failure, timeout, idempotency, consistency, ordering và lifecycle khi có liên quan.
7. **Tách adapter:** chuyển đổi giữa contract và model nội bộ/ngoài ở boundary.
8. **Thêm fake hoặc stub có chủ đích:** kiểm thử logic consumer mà không phụ thuộc hạ tầng.
9. **Viết contract test:** xác minh implementation tuân thủ guarantee chung.
10. **Kiểm tra integration:** xác minh database, HTTP, broker, transaction hoặc serialization thật.
11. **Chuyển consumer:** thay dependency cũ bằng port mới, giữ hành vi đã cam kết.
12. **Loại bỏ API cũ:** chỉ sau khi đã chuyển hết caller và có lộ trình tương thích phù hợp.
13. **Theo dõi sau thay đổi:** quan sát lỗi contract, số consumer bị ảnh hưởng và lịch sử đồng thay đổi.

Không nên tách hàng loạt interface trước khi hiểu cách chúng được sử dụng. Một hợp đồng nhỏ cần xuất phát từ một nhu cầu thật và có consumer xác định.

## 19. Những sai lầm thường gặp

- **Chỉ viết chữ ký mà không mô tả hành vi:** caller vẫn phải đoán timeout, retry và side effect.
- **Thiết kế theo provider:** contract chứa tên class, DTO hoặc SDK của bên triển khai.
- **Interface quá rộng:** consumer phụ thuộc vào nhiều capability không liên quan.
- **Interface quá nhỏ và chatty:** một use case cần nhiều lời gọi và trạng thái trung gian.
- **Không phân biệt lỗi nghiệp vụ và lỗi kỹ thuật:** caller xử lý sai hoặc retry không an toàn.
- **Coi timeout là thất bại chắc chắn:** side effect có thể đã xảy ra.
- **Không ghi idempotency:** retry có thể tạo thao tác trùng.
- **Không mô tả thời gian và freshness:** consumer hiểu sai tuổi dữ liệu hoặc expiration.
- **Không mô tả consistency:** consumer giả định dữ liệu đọc sau ghi luôn cập nhật ngay.
- **Gọi assumption là guarantee:** trách nhiệm bảo đảm không có owner.
- **Ghi mọi chi tiết implementation vào contract:** làm contract khó thay đổi.
- **Không kiểm thử behavioral contract:** các adapter cùng biên dịch nhưng hành vi khác nhau.
- **Version hóa quá mức:** tạo chi phí quản lý mà không có nhu cầu tương thích.
- **Không có deprecation plan:** consumer cũ bị phá khi provider thay đổi.

## 20. Checklist thiết kế hợp đồng

- [ ] Consumer và capability cụ thể đã được xác định.
- [ ] Tên port diễn tả nhu cầu nghiệp vụ, không gắn với provider.
- [ ] Request và result có kiểu, tên và đơn vị rõ ràng.
- [ ] Contract không làm lộ entity, schema hoặc SDK nội bộ.
- [ ] Phương thức có precondition và validation rõ.
- [ ] Postcondition và invariant có thể quan sát được.
- [ ] Thành công, từ chối, lỗi kỹ thuật và outcome unknown được phân biệt.
- [ ] Idempotency, retry và deduplication được mô tả khi có side effect.
- [ ] Timeout, expiry, freshness và clock semantics được ghi rõ khi liên quan.
- [ ] Consistency, ordering và concurrency guarantee được công bố.
- [ ] Side effect, ownership và lifecycle được xác định.
- [ ] Caller obligation, provider guarantee, environmental assumption và business policy không bị trộn lẫn.
- [ ] Có contract test cho hành vi chung.
- [ ] Có integration test cho guarantee phụ thuộc hạ tầng.
- [ ] Versioning và deprecation phản ánh mức độ tương thích thực tế.
- [ ] Contract đủ gắn kết nhưng không buộc consumer gọi nhiều bước vụn.
- [ ] Có kế hoạch chuyển consumer và loại bỏ hợp đồng cũ.

Thiết kế hợp đồng nhỏ và mô tả giả định hành vi giúp các thành phần cộng tác dựa trên cam kết có thể hiểu và kiểm chứng. Chữ ký cho biết dữ liệu và thao tác; behavioral contract làm rõ điều kiện, kết quả, lỗi, thời gian, side effect và trách nhiệm của từng bên. Khi port phản ánh nhu cầu consumer, adapter giữ chi tiết triển khai và các guarantee được kiểm tra bằng test phù hợp, hệ thống có thể thay implementation với ít tác động dây chuyền hơn mà vẫn giữ hành vi nhất quán.

