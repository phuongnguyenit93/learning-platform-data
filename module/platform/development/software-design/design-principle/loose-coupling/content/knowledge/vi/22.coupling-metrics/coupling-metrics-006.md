# Đánh giá lượng kiến thức bên sử dụng cần biết

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao coupling tăng khi consumer phải biết nhiều chi tiết về cấu trúc và quy tắc nội bộ của provider.
- Phân biệt kiến thức cần thiết để dùng một capability với kiến thức thừa về cách capability được triển khai.
- Áp dụng Information Hiding, Principle of Least Knowledge và Law of Demeter đúng theo ngữ cảnh.
- Thiết kế API, command, query và DTO sao cho consumer chỉ nhận thông tin cần cho trách nhiệm của nó.
- Nhận diện các dấu hiệu rò rỉ abstraction qua object graph, getter chain, ORM entity và cấu hình.
- Dùng coupling metrics, contract tests và kịch bản thay đổi để đánh giá mức độ phụ thuộc.
- Cân bằng giữa giảm kiến thức phải biết và tránh tạo quá nhiều tầng abstraction.

## 1. Lượng kiến thức consumer phải biết là một dạng coupling

Một thành phần sử dụng (consumer) cần biết một số điều về thành phần cung cấp (provider) để cộng tác: capability nào tồn tại, gọi bằng cách nào, dữ liệu nào được yêu cầu và kết quả có ý nghĩa gì. Những điều đó tạo thành hợp đồng cần thiết.

Coupling tăng khi consumer phải biết thêm những chi tiết không thuộc hợp đồng ổn định, chẳng hạn:

- Cấu trúc object bên trong provider.
- Thứ tự gọi nhiều method nội bộ để hoàn thành một hành động.
- Quan hệ giữa các entity hoặc bảng database.
- Quy tắc mặc định, trạng thái trung gian và cờ cấu hình không được công bố rõ.
- Cách provider lưu cache, quản lý transaction hoặc khởi tạo resource.
- Một chuỗi bước phải lặp lại ở nhiều consumer.

Ví dụ, một consumer muốn xác nhận đơn hàng có thể chỉ cần biết capability “giữ tồn kho”. Nếu nó phải biết Order có collection nào, Inventory lưu reservation ra sao, trạng thái nào phải cập nhật trước và bảng nào cần đọc, consumer đang mang quá nhiều kiến thức về provider.

Mỗi chi tiết consumer phải biết đều có thể trở thành một điểm phải sửa khi implementation thay đổi. Nếu provider đổi cấu trúc nội bộ nhưng kết quả nghiệp vụ không đổi, consumer vẫn có thể bị buộc phải thay mã. Đó là dấu hiệu của coupling không cần thiết.

Mục tiêu thiết kế là để consumer biết **điều gì được bảo đảm và cách yêu cầu capability**, trong khi provider giữ quyền quyết định cách thực hiện.

## 2. Phân biệt kiến thức cần thiết và kiến thức rò rỉ

Không phải mọi thông tin consumer biết đều là xấu. Một hợp đồng hữu ích phải công bố đủ semantics để consumer sử dụng an toàn.

### 2.1. Kiến thức cần thiết

Consumer có thể cần biết:

- Tên và mục đích của capability.
- Input bắt buộc, kiểu dữ liệu, đơn vị và giới hạn hợp lệ.
- Output và ý nghĩa của từng trạng thái.
- Các lỗi có thể xảy ra và cách phân biệt retryable với permanent failure.
- Bảo đảm về transaction, consistency, ordering hoặc idempotency nếu chúng ảnh hưởng cách dùng.
- Quyền truy cập và dữ liệu nào được phép gửi.

Đây là kiến thức thuộc hợp đồng. Nếu không công bố, consumer phải đoán hoặc tự tạo giả định.

### 2.2. Kiến thức rò rỉ

Consumer thường không nên cần biết:

- Provider dùng bao nhiêu class nội bộ để thực hiện một thao tác.
- Entity được ánh xạ thành bảng hoặc quan hệ ORM nào.
- Cache key được tạo theo thuật toán nào.
- Provider dùng framework, SDK hoặc database cụ thể nào.
- Trường private nào quyết định trạng thái nội bộ.
- Một thao tác cần gọi chuỗi method nào vì provider không đóng gói được quy trình.

Những chi tiết này có thể thay đổi mà không làm thay đổi capability công khai. Khi chúng xuất hiện trong consumer, ranh giới đang để lộ implementation.

### 2.3. Câu hỏi kiểm tra

Với mỗi điều consumer cần biết, hãy hỏi:

1. Nếu provider thay implementation nhưng giữ nguyên kết quả theo hợp đồng, thông tin này có còn cần thiết không?
2. Consumer có thể yêu cầu một hành động bằng một lời gọi có ý nghĩa thay vì tự điều khiển nhiều bước không?
3. Thông tin này có thể được provider chuyển thành kết quả hoặc value object ổn định không?
4. Consumer có đang phụ thuộc vào một giả định không được tài liệu hoặc test bảo vệ không?

Nếu câu trả lời cho câu đầu là “không”, đó có thể là chi tiết triển khai đang bị rò rỉ.

## 3. Information Hiding và Encapsulation

Information Hiding (ẩn thông tin) là nguyên tắc giữ các quyết định thiết kế dễ thay đổi phía sau một ranh giới, để thành phần khác không phải dựa vào chúng. Encapsulation (đóng gói) tổ chức trạng thái và hành vi bên trong một abstraction, kiểm soát cách bên ngoài tương tác với nó.

Hai khái niệm hỗ trợ nhau:

- Encapsulation bảo vệ trạng thái và các invariant của một đối tượng.
- Information Hiding giới hạn những quyết định mà consumer được phép biết hoặc phụ thuộc.

Một class có thể dùng private field nhưng vẫn làm lộ quá nhiều kiến thức nếu public API trả về object graph nội bộ và yêu cầu consumer thao tác từng phần.

Ví dụ:

~~~java
public class Order {
    private final List<OrderLine> lines;
    private OrderStatus status;

    public List<OrderLine> getLines() {
        return lines;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
~~~

Nếu getLines() trả về collection mutable, consumer có thể sửa trực tiếp nội dung và làm hỏng invariant. Ngay cả khi collection là immutable, consumer vẫn phải biết cách duyệt từng line, tính tổng và tự quyết định điều kiện xác nhận nếu API không cung cấp hành vi cần thiết.

Một API có thể đóng gói tốt hơn:

~~~java
public class Order {
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Money total() {
        return lines.stream()
            .map(OrderLine::subtotal)
            .reduce(Money.zero(), Money::add);
    }

    public void confirm() {
        if (lines.isEmpty()) {
            throw new EmptyOrderException();
        }
        if (status != OrderStatus.PENDING) {
            throw new InvalidOrderStateException(status);
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

Consumer yêu cầu Order thực hiện hành vi có ý nghĩa. Order tự bảo vệ invariant của nó. API vẫn có thể cung cấp query cần thiết, nhưng không buộc consumer phải tái tạo quy tắc nội bộ.

## 4. Principle of Least Knowledge và Law of Demeter

Principle of Least Knowledge khuyến khích một thành phần chỉ biết những collaborator và hợp đồng trực tiếp cần thiết để hoàn thành trách nhiệm của nó.

Law of Demeter thường được diễn đạt bằng heuristic “chỉ nói chuyện với bạn bè trực tiếp”. Một method thường nên tương tác với:

- Chính object hiện tại.
- Tham số được truyền vào.
- Object do nó tạo ra.
- Các collaborator trực tiếp mà nó sở hữu hoặc được inject.

Nó cảnh báo về việc đi xuyên qua object graph để điều khiển các object bên trong collaborator.

### 4.1. Getter chain làm lộ cấu trúc

Ví dụ:

~~~java
String city = order.getCustomer()
    .getAddress()
    .getPostalAddress()
    .getCity();
~~~

Consumer phải biết Order có Customer, Customer có Address và Address có PostalAddress. Nếu provider đổi cấu trúc từ Address sang DeliveryLocation, consumer bị ảnh hưởng dù nhu cầu chỉ là lấy thành phố giao hàng.

Một API hướng về nhu cầu:

~~~java
String city = order.deliveryCity();
~~~

Hoặc nếu thông tin thuộc một capability riêng:

~~~java
DeliveryDestination destination =
    deliveryAddressQuery.forOrder(orderId);
String city = destination.city();
~~~

Lựa chọn phụ thuộc ownership. Điều quan trọng là consumer không cần biết toàn bộ chuỗi object trung gian.

### 4.2. Không áp dụng Law of Demeter như luật đếm dấu chấm

Một biểu thức có nhiều dấu chấm không tự động là thiết kế xấu. Ví dụ, gọi nhiều method trên một value object do consumer sở hữu có thể hoàn toàn hợp lý.

Điều cần xem xét là consumer có đi xuyên qua abstraction để thao tác vào phần nội bộ của collaborator hay không. Hãy đánh giá theo quyền sở hữu, ngữ nghĩa và lý do thay đổi, không chỉ số dấu chấm trong source code.

## 5. Tell, Don't Ask: yêu cầu hành vi thay vì lấy dữ liệu để tự điều khiển

Tell, Don't Ask khuyến khích gửi yêu cầu có ý nghĩa cho object sở hữu trạng thái, thay vì lấy nhiều thuộc tính rồi để consumer quyết định thay object.

Ví dụ:

~~~java
if (order.getStatus() == OrderStatus.PENDING
        && !order.getLines().isEmpty()) {
    order.setStatus(OrderStatus.CONFIRMED);
}
~~~

Consumer phải biết trạng thái hợp lệ, điều kiện có dòng hàng và cách chuyển trạng thái.

Có thể chuyển trách nhiệm:

~~~java
order.confirm();
~~~

Order tự kiểm tra invariant và thay đổi trạng thái. Consumer biết rằng nó có thể yêu cầu xác nhận; nó không cần sao chép quy tắc.

### 5.1. Khi nào query vẫn là lựa chọn đúng?

Không phải mọi tương tác đều nên biến thành command. Màn hình cần hiển thị tên, tổng tiền và trạng thái có thể cần query/read model. Báo cáo có thể cần dữ liệu để tính toán theo mục đích của nó.

Tell, Don't Ask phù hợp nhất khi consumer đang lấy trạng thái để quyết định và sửa trạng thái mà provider có trách nhiệm bảo vệ. Query là hợp lý khi consumer thực sự cần thông tin để trình bày hoặc phân tích và hợp đồng công bố rõ semantics.

### 5.2. Tránh biến provider thành “object thông minh biết mọi thứ”

Không chuyển mọi logic từ consumer vào một service khổng lồ. Hành vi nên nằm ở nơi sở hữu invariant hoặc quy tắc tương ứng. Application service điều phối use case; domain object bảo vệ invariant của nó; adapter thực hiện giao tiếp bên ngoài.

## 6. API nên diễn đạt capability, không phơi bày chuỗi thao tác nội bộ

Một API đòi consumer gọi nhiều bước theo đúng thứ tự có thể làm lộ lifecycle:

~~~java
reservation.start();
reservation.loadItems(orderId);
reservation.validateCustomer(customerId);
reservation.calculateAvailability();
reservation.updateRows();
reservation.finish();
~~~

Consumer phải biết thứ tự, bước nào bắt buộc và điều gì xảy ra nếu một bước lỗi. Nhiều consumer có thể sao chép cùng một trình tự nhưng xử lý lỗi khác nhau.

Nếu đây là một use case có ý nghĩa, có thể đóng gói thành capability:

~~~java
ReservationResult reserve(ReserveInventoryCommand command);
~~~

Provider chịu trách nhiệm điều phối các bước nội bộ, transaction và invariant trong phạm vi của nó. Consumer chỉ xử lý kết quả theo hợp đồng.

Nếu quy trình thật sự kéo dài qua nhiều dịch vụ và cần trạng thái trung gian, không nên giả vờ nó là một method đồng bộ đơn giản. Hãy công bố workflow state, command/event và cách theo dõi tiến trình. Hợp đồng tốt không che giấu tính bất đồng bộ có ý nghĩa nghiệp vụ.

## 7. Thiết kế port theo ngôn ngữ của consumer

Dependency Inversion giúp consumer phụ thuộc vào abstraction phù hợp với nhu cầu của nó. Port nên mô tả capability và kết quả mà consumer cần, thay vì sao chép toàn bộ API của thư viện hoặc service provider.

Ví dụ:

~~~java
public interface InventoryReservation {
    ReservationResult reserve(ReserveInventoryCommand command);
}

public record ReserveInventoryCommand(
    String orderId,
    List<ReservationLine> lines
) {}

public record ReservationLine(
    String sku,
    int quantity
) {}
~~~

Consumer không cần biết:

- Inventory đang dùng JPA hay JDBC.
- Reservation được lưu trong một bảng hay nhiều bảng.
- Provider có bao nhiêu repository.
- SDK hoặc message broker cụ thể nào được dùng.

Nó cần biết reservation được chấp nhận hay từ chối, mã tham chiếu nào được trả và kết quả có thể retry hay không.

### 7.1. Hợp đồng không nên quá chung chung

Một interface như GenericProcessor.process(Object data) giảm số method nhưng không giảm kiến thức. Consumer phải tự biết object nào được truyền, field nào cần có và kết quả nào sẽ xuất hiện.

Tên capability và kiểu dữ liệu nên thể hiện ý nghĩa nghiệp vụ đủ rõ. Abstraction quá tổng quát chuyển sự phức tạp sang consumer thay vì ẩn nó đi.

### 7.2. Tránh contract module trở thành nơi chứa mọi thứ

Một module shared chứa entity, repository, service, enum, cấu hình và helper của mọi domain sẽ tạo một điểm phụ thuộc rộng. Hãy chỉ công bố những kiểu thật sự cần dùng qua ranh giới và có semantics ổn định.

## 8. DTO, read model và rò rỉ object graph

DTO (Data Transfer Object) có thể giới hạn dữ liệu consumer nhận. Một DTO tốt được thiết kế theo use case hoặc hợp đồng, không phải bản sao tự động của database entity.

Ví dụ, một màn hình đơn hàng có thể cần:

~~~java
public record OrderSummary(
    String orderId,
    String displayStatus,
    Money total,
    String deliveryCity
) {}
~~~

Consumer nhận đúng dữ liệu cần để hiển thị. Nó không cần tải toàn bộ Customer entity, Payment entity, Address entity và quan hệ ORM.

### 8.1. Vì sao trả ORM entity có thể làm tăng coupling?

Khi API trả trực tiếp entity:

- Consumer có thể phụ thuộc vào tên field và quan hệ persistence.
- Lazy-loading có thể kích hoạt query ngoài dự kiến.
- Serialization có thể đi theo object graph sâu hoặc vòng.
- Thay đổi schema có thể làm đổi API.
- Consumer có thể sửa trạng thái mà provider cần kiểm soát.
- Trường nội bộ hoặc dữ liệu nhạy cảm có thể bị lộ.

DTO tạo một ranh giới chuyển đổi rõ ràng. Entity có thể thay đổi mà response contract vẫn giữ nguyên.

### 8.2. DTO không phải lúc nào cũng cần

Trong một module nhỏ, cùng ownership và cùng lifecycle, dùng domain object trực tiếp có thể hợp lý. Việc tạo DTO cho mọi method nội bộ làm tăng mapping và số kiểu dữ liệu mà không giảm coupling đáng kể.

Hãy dùng DTO khi cần bảo vệ ranh giới, định hình dữ liệu cho consumer hoặc tách schema bên ngoài khỏi mô hình nội bộ.

## 9. Giảm kiến thức về trạng thái và quy tắc

Consumer thường phải biết nhiều hơn dự kiến khi provider công bố trạng thái quá chi tiết hoặc để consumer tự ghép quy tắc.

Ví dụ, thay vì trả về các cờ nội bộ:

~~~java
public record InventoryDetails(
    int onHand,
    int reserved,
    int damaged,
    int pendingAdjustment,
    boolean warehouseLocked
) {}
~~~

Consumer có thể phải tự tính khả năng bán bằng một công thức mà Inventory Service mới hiểu đầy đủ.

Nếu consumer chỉ cần quyết định có thể đặt hàng hay không, hợp đồng có thể cung cấp kết quả:

~~~java
public record AvailabilityResult(
    boolean available,
    int quantityCanBeReserved,
    String reasonCode
) {}
~~~

Nếu consumer cần phân tích chi tiết, có thể cung cấp một read model riêng với semantics rõ. Không nên ép mọi consumer sử dụng cùng một response chi tiết.

### 9.1. Tránh công bố enum nội bộ

Nếu provider trả về enum có các trạng thái kỹ thuật như NEW_ROW, LOCK_PENDING, RETRY_2 hoặc DB_SYNCED, consumer có thể bị ràng buộc vào lifecycle nội bộ.

Hãy chuyển thành trạng thái công khai có ý nghĩa như AVAILABLE, RESERVED, REJECTED hoặc PROCESSING. Nếu trạng thái mới được thêm trong tương lai, consumer cần có chính sách xử lý giá trị chưa biết.

### 9.2. Công bố lý do cần thiết, không công bố toàn bộ cách quyết định

Reason code có thể giúp consumer hiển thị thông báo hoặc chọn hành động. Nhưng không nhất thiết công bố toàn bộ rule engine, fraud score, threshold hoặc nội dung cấu hình nội bộ.

Thông tin giải thích nên đủ để consumer xử lý đúng, đồng thời giữ quyết định nhạy cảm ở owner.

## 10. Kiến thức về thời gian, consistency và lỗi cũng là hợp đồng

Giảm kiến thức không có nghĩa làm hợp đồng mơ hồ. Consumer cần biết các semantics có thể ảnh hưởng trực tiếp đến quyết định.

Ví dụ, nếu một API giữ hàng trả về Accepted, consumer cần biết:

- Hàng đã được reserve bền vững hay chỉ mới kiểm tra khả năng?
- Reservation có thời hạn không?
- Request lặp với cùng key có tạo reservation mới không?
- Kết quả có thể là Unknown sau timeout không?
- Consumer có cần gọi confirm/release sau đó không?

Nếu những điều này không được công bố, consumer phải đoán và thường sẽ tự xây logic phụ thuộc vào cách provider đang hoạt động.

### 10.1. Không che giấu eventual consistency

Nếu query trả projection có thể trễ, hợp đồng cần nói rõ freshness hoặc version. Consumer không nên nghĩ rằng dữ liệu luôn là trạng thái mới nhất.

Có thể trả version, updatedAt hoặc trạng thái đang đồng bộ nếu consumer cần biết. Không cần phơi bày toàn bộ pipeline cập nhật projection.

### 10.2. Phân biệt lỗi nghiệp vụ và lỗi kỹ thuật

Consumer cần biết yêu cầu bị từ chối vì quy tắc nghiệp vụ hay vì hạ tầng chưa xác định kết quả. Nhưng nó không cần biết toàn bộ exception hierarchy của database driver hoặc HTTP client.

Adapter có thể ánh xạ lỗi nội bộ thành nhóm lỗi ổn định: invalid request, rejected, unavailable, retryable failure và unknown outcome.

## 11. Cấu hình và giả định ngầm có thể làm tăng lượng kiến thức

Consumer đôi khi phải biết một số quy tắc không xuất hiện trong chữ ký API:

- Phải gọi init() trước method chính.
- Phải cấu hình timeout ở hai nơi.
- Phải tạo một thread riêng cho từng instance.
- Phải gửi một header hoặc cờ đặc biệt.
- Phải gọi close() sau một chuỗi thao tác.
- Phải retry sau một mã lỗi cụ thể dù tài liệu không nói rõ.

Đây là kiến thức về lifecycle và vận hành. Nếu nó cần thiết, hãy đóng gói trong factory, builder, adapter hoặc cấu hình tập trung. Nếu consumer cần thực hiện thủ công, hãy công bố thành hợp đồng rõ và kiểm thử.

Ví dụ, thay vì để mọi consumer tự tạo HTTP client:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
~~~

Ứng dụng có thể cung cấp một gateway đã cấu hình theo chính sách:

~~~java
PaymentGateway gateway = paymentGatewayFactory.create();
~~~

Consumer chỉ biết capability thanh toán. Factory/adapter chịu trách nhiệm cấu hình client, credential, timeout và lifecycle.

## 12. Đánh giá bằng coupling metrics

Lượng kiến thức consumer cần biết không thể đo chính xác bằng một con số duy nhất. Metrics giúp tìm vùng cần xem xét; review hợp đồng và kịch bản thay đổi mới cho biết coupling đó có gây tác động thực tế hay không.

### 12.1. Coupling Between Objects (CBO)

CBO thường đếm số class khác nhau mà một class có quan hệ coupling theo định nghĩa của công cụ hoặc phương pháp đo. CBO cao có thể cho thấy class biết hoặc sử dụng nhiều collaborator.

Giới hạn:

- Một class có nhiều dependency nhỏ, ổn định có thể vẫn dễ hiểu.
- Một class chỉ phụ thuộc một service nhưng phải biết hàng chục chi tiết nội bộ của service đó vẫn có thể coupling cao về mặt semantics.
- Kết quả phụ thuộc vào cách công cụ tính field, method call, inheritance và type reference.

### 12.2. Fan-out và efferent coupling

Fan-out hoặc efferent coupling mô tả số thành phần mà một thành phần phụ thuộc vào. Fan-out cao có thể làm thay đổi ở nhiều provider ảnh hưởng đến consumer.

Hãy xem consumer có thực sự cần từng dependency hay đang dùng chúng để thực hiện một quy trình nên được đóng gói ở một abstraction khác.

### 12.3. Afferent coupling

Afferent coupling mô tả số thành phần phụ thuộc vào một thành phần. Một module có nhiều consumer cần giữ hợp đồng ổn định hơn vì thay đổi của nó có thể lan rộng.

Nếu một API được nhiều consumer sử dụng, cần quản lý version, semantics và compatibility cẩn thận. Nhưng số consumer cao không tự động có nghĩa thiết kế xấu; một abstraction ổn định có thể được tái sử dụng rộng.

### 12.4. Instability

Một metric thường dùng ở cấp package là:

$$
I = \frac{C_e}{C_a + C_e}
$$

Trong đó:

- Ce là efferent coupling, số package mà package đang xét phụ thuộc.
- Ca là afferent coupling, số package phụ thuộc vào package đang xét.
- I nằm trong khoảng 0 đến 1 khi tổng mẫu số khác 0.

I gần 0 cho thấy package được nhiều package khác phụ thuộc và ít phụ thuộc ra ngoài; I gần 1 cho thấy package phụ thuộc nhiều package khác và ít consumer nội bộ.

Instability không đo trực tiếp chất lượng abstraction hoặc lượng kiến thức consumer phải biết. Dùng nó để đặt câu hỏi về hướng phụ thuộc, không dùng làm điểm số chất lượng độc lập.

### 12.5. Đánh giá kết hợp

Khi một consumer có fan-out hoặc CBO cao, hãy xem thêm:

- Bao nhiêu dependency là API ổn định và bao nhiêu là implementation detail?
- Có getter chain hoặc object graph traversal không?
- Một use case có phải gọi nhiều collaborator theo thứ tự cố định không?
- Consumer có lặp lại cùng một quy tắc ở nhiều nơi không?
- Thay một provider có buộc sửa nhiều consumer không?
- Consumer test có cần biết cách provider lưu trữ dữ liệu không?

Metrics giúp chọn nơi điều tra. Bằng chứng chính là khả năng thay đổi implementation mà không phải sửa consumer khi contract vẫn được giữ.

## 13. Kịch bản thực tế: consumer phải biết quá nhiều về đơn hàng

Giả sử một màn hình checkout cần hiển thị tổng tiền và quyết định có thể xác nhận đơn hay không. Cách triển khai ban đầu:

~~~java
if (order.getStatus() == OrderStatus.PENDING
        && !order.getLines().isEmpty()
        && order.getCustomer().getAccount().isActive()
        && order.getPayment().getAuthorization().isValid()) {
    order.setStatus(OrderStatus.CONFIRMED);
}
~~~

Checkout biết:

- Order có status và lines.
- Customer có Account.
- Payment có Authorization.
- Trạng thái nào được xem là hợp lệ.
- Quy tắc xác nhận và cách cập nhật status.

Khi cấu trúc Customer hoặc Payment thay đổi, Checkout phải sửa dù use case không đổi.

### 13.1. Xác định owner của từng quyết định

- Order sở hữu điều kiện chuyển trạng thái đơn hàng.
- Customer/Account sở hữu trạng thái tài khoản.
- Payment sở hữu kết quả authorization.
- Checkout/Application Service điều phối việc lấy các kết quả cần thiết.

Không nên chuyển mọi quyết định sang Order nếu chúng thuộc owner khác. Cần lấy kết quả từ từng capability qua hợp đồng rõ.

### 13.2. Tạo capability và kết quả có ngữ nghĩa

~~~java
public interface OrderConfirmationPolicy {
    ConfirmationDecision evaluate(String orderId);
}

public record ConfirmationDecision(
    boolean allowed,
    String reasonCode
) {}
~~~

Implementation điều phối các capability cần thiết, sau đó trả quyết định đã được chuẩn hóa. Nếu policy là một use case của application layer, nó có thể gọi Order, Customer và Payment ports. Các module không cần gọi ngược lẫn nhau.

Order vẫn bảo vệ invariant nội bộ khi chuyển trạng thái:

~~~java
order.confirm(decision);
~~~

Tùy mô hình, decision có thể chỉ là kết quả đã được xác minh chứ không thay thế các invariant mà Order phải tự bảo vệ.

### 13.3. Đánh giá lại kiến thức consumer

Checkout giờ biết:

- Có một capability đánh giá điều kiện xác nhận.
- Kết quả gồm allowed và reasonCode.
- Nếu được phép, nó yêu cầu Order xác nhận theo hợp đồng.

Checkout không cần biết object graph nội bộ của Customer và Payment. Số lượng collaborator có thể vẫn tồn tại ở application service, nhưng chi tiết không còn rò rỉ sang UI hoặc consumer khác.

## 14. Kiểm thử lượng kiến thức consumer cần biết

Không có assertion trực tiếp cho “consumer biết quá nhiều”, nhưng có thể thiết kế test để phát hiện coupling qua hành vi và ranh giới.

### 14.1. Consumer contract test

Kiểm tra consumer chỉ cần input/output đã công bố:

- Consumer có thể gọi capability bằng command hoặc query hợp lệ.
- Kết quả được diễn giải qua trạng thái và reason code ổn định.
- Consumer không phải đọc entity hoặc bảng nội bộ.
- Provider có thể thay implementation mà test consumer không đổi.

### 14.2. Provider contract test

Chạy cùng contract suite trên các adapter hoặc implementation khác nhau. Nếu một provider thay SDK hoặc database nhưng test consumer vẫn pass, abstraction đang bảo vệ được một phần thay đổi.

### 14.3. Architecture test

Có thể kiểm tra:

- UI không import persistence entity.
- Domain không phụ thuộc framework hoặc adapter.
- Module consumer không import package implementation của provider.
- Contract module không chứa repository hoặc class nội bộ.
- Dependency giữa module tuân theo hướng đã quy định.

### 14.4. Change-oriented test

Đặt một câu hỏi thực tế: nếu đổi ORM, cấu trúc aggregate, provider SDK hoặc cách lưu cache mà giữ nguyên contract, những test nào cần sửa?

Nếu test của consumer phải thay chỉ vì field hoặc class nội bộ đổi, consumer có thể đang phụ thuộc quá sâu. Nếu chỉ adapter/provider tests thay, ranh giới đang làm đúng vai trò.

## 15. Quy trình đánh giá một consumer

Khi review một quan hệ cộng tác, hãy làm theo trình tự:

1. **Xác định trách nhiệm consumer:** nó cần hoàn thành use case hoặc truy vấn nào?
2. **Liệt kê kiến thức đang sử dụng:** class, field, trạng thái, thứ tự gọi, config, exception và data shape.
3. **Phân loại kiến thức:** hợp đồng cần thiết hay chi tiết implementation?
4. **Xác định owner:** thành phần nào sở hữu dữ liệu, invariant và quyết định?
5. **Tìm đường đi thừa:** getter chain, service call chain, shared entity hoặc lệnh gọi nhiều bước.
6. **Thiết kế contract nhỏ:** capability, command, query, result hoặc DTO theo nhu cầu consumer.
7. **Giữ semantics quan trọng:** lỗi, timing, consistency, idempotency, authorization và lifecycle.
8. **Đặt implementation sau adapter:** ánh xạ model, exception và resource nội bộ tại boundary.
9. **Đo và kiểm thử:** xem CBO/fan-out, contract tests, architecture rules và scenario tests.
10. **Thử một thay đổi:** thay implementation mà giữ contract để xem consumer có phải sửa không.

## 16. Cân bằng giữa giảm kiến thức và tạo abstraction

Giảm kiến thức consumer cần biết không có nghĩa tạo interface, facade hoặc DTO cho mọi class.

Abstraction mới có giá:

- Thêm kiểu dữ liệu và mapping.
- Thêm indirection khi đọc code.
- Cần owner và chính sách version.
- Có thể làm mất khả năng biểu đạt một capability nếu thiết kế quá chung.
- Có thể che giấu lỗi hoặc consistency semantics nếu contract không đầy đủ.

Tạo abstraction khi nó bảo vệ một quyết định dễ thay đổi, giới hạn một dependency không ổn định hoặc thể hiện một capability có ý nghĩa. Giữ tương tác trực tiếp khi các thành phần cùng ownership, thay đổi cùng nhau và không có ranh giới cần bảo vệ.

Một facade tốt giảm số khái niệm consumer phải hiểu. Một facade xấu chỉ gom nhiều method vào một class nhưng vẫn yêu cầu consumer biết thứ tự, trạng thái và quy tắc nội bộ.

## 17. Những sai lầm thường gặp

**Đếm số method thay vì xem semantics.** API ít method vẫn có thể yêu cầu consumer biết nhiều trạng thái và giả định. Kiểm tra cả input, output, timing và side effect.

**Coi mọi getter chain là sai.** Một value object có thể cung cấp dữ liệu hợp lý. Tập trung vào việc consumer có đi xuyên abstraction của collaborator hay không.

**Áp dụng Tell, Don't Ask cho mọi query.** Màn hình và báo cáo cần dữ liệu để hiển thị hoặc phân tích. Chỉ chuyển hành vi về owner khi nó bảo vệ invariant hoặc quy tắc thuộc owner.

**Trả toàn bộ entity để consumer tự chọn field.** Điều này làm lộ object graph, persistence model và dữ liệu không cần thiết. Dùng DTO/read model theo use case.

**Tạo interface quá tổng quát.** Consumer vẫn phải biết kiểu dữ liệu và quy tắc ẩn. Thiết kế capability và contract có ngữ nghĩa rõ.

**Đưa mọi logic vào facade.** Facade có thể trở thành nơi chứa mọi trách nhiệm. Giữ invariant tại owner và dùng application service để điều phối.

**Chỉ dùng coupling metric làm mục tiêu.** CBO thấp không chứng minh hợp đồng tốt. Kết hợp metric với review và change-oriented tests.

**Che giấu consistency hoặc error semantics.** Consumer không biết kết quả có thể stale, timeout hay unknown. Công bố bảo đảm cần thiết mà không phơi bày implementation.

**Tạo shared module quá rộng.** Mọi consumer phải phụ thuộc vào một tập type lớn. Chỉ chia sẻ contract ổn định và cần thiết.

## 18. Checklist review

- Consumer có biết đúng capability và semantics cần thiết không?
- Có phải biết cấu trúc object, bảng hoặc ORM entity nội bộ không?
- Có getter chain hoặc method chain đi xuyên qua collaborator không?
- Consumer có tự tái tạo invariant hoặc quy tắc của provider không?
- Một hành động có cần nhiều bước theo thứ tự mà provider nên đóng gói không?
- Port/API có được thiết kế theo nhu cầu của consumer không?
- DTO/read model có chỉ chứa dữ liệu cần thiết và tránh lộ PII/internal state không?
- Error, timing, consistency, retry, idempotency và lifecycle đã được công bố khi cần chưa?
- Consumer có phụ thuộc vào SDK/framework hoặc cấu hình provider không?
- Coupling metrics có chỉ ra fan-out hoặc CBO cần xem xét không?
- Contract test có thể chạy với nhiều implementation không?
- Thay đổi implementation giữ nguyên contract có buộc consumer sửa không?
- Abstraction mới có bảo vệ quyết định dễ thay đổi và giữ cohesion không?

Lượng kiến thức consumer phải biết là một chỉ dấu quan trọng của coupling. Một hợp đồng tốt cung cấp đủ semantics để consumer hành động an toàn, nhưng giữ cấu trúc object, quy tắc nội bộ và chi tiết hạ tầng phía sau boundary. Hãy tìm những getter chain, trạng thái và chuỗi thao tác khiến consumer phải hiểu provider quá sâu; xác định owner rồi thay bằng capability, command, query hoặc DTO có ngữ nghĩa rõ. Coupling metrics giúp chọn nơi điều tra, còn contract tests và kịch bản thay implementation chứng minh liệu ranh giới có thực sự bảo vệ consumer hay không.
