# Phân tích số kiểu được sử dụng và giới hạn của chỉ số coupling

**Chương:** Đo lường liên kết  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Khi đánh giá một lớp hoặc module có liên kết chặt hay không, một câu hỏi hữu ích là: nó phải biết và sử dụng bao nhiêu kiểu dữ liệu bên ngoài? Một lớp tham chiếu tới nhiều repository, SDK, entity, framework type và service thường có nhiều điểm phụ thuộc hơn một lớp chỉ cộng tác qua một vài hợp đồng nhỏ. Số kiểu được sử dụng vì vậy có thể làm tín hiệu ban đầu để tìm những nơi cần xem xét.

Trong phân tích thiết kế hướng đối tượng, **Coupling Between Objects (CBO)** thường được dùng để mô tả số lớp khác mà một lớp có quan hệ phụ thuộc. Một số công cụ hoặc quy ước dự án dùng biến thể gần với số kiểu được tham chiếu trực tiếp. Cách đếm cụ thể không hoàn toàn giống nhau giữa các công cụ: có công cụ tính kiểu xuất hiện trong chữ ký, có công cụ tính thêm lời gọi phương thức, annotation hoặc quan hệ kế thừa. Vì vậy, trước khi so sánh, cần thống nhất phạm vi và quy tắc đếm.

Chỉ số này hữu ích để phát hiện lớp có nhiều dependency trực tiếp, nhưng không phải thước đo đầy đủ của chất lượng thiết kế. Một lớp dùng mười kiểu ổn định, nhỏ và trừu tượng có thể dễ thay đổi hơn lớp chỉ dùng ba kiểu nhưng cả ba đều là implementation cụ thể, biến động mạnh và chi phối nghiệp vụ. Bài học này giải thích cách đếm số kiểu được sử dụng, cách đọc CBO và các chỉ số liên quan, những gì chúng không phản ánh và cách kết hợp chúng với bằng chứng kiến trúc khác.

## 1. Số kiểu được sử dụng nói lên điều gì?

Một lớp phụ thuộc vào kiểu khác khi cấu trúc hoặc hành vi của nó cần biết kiểu đó. Ví dụ, một application service có thể:

- nhận `CreateOrderCommand` làm tham số;
- gọi `OrderRepository` để lưu đơn hàng;
- dùng `InventoryPort` để giữ chỗ;
- trả về `OrderReceipt`;
- dùng `Clock` để lấy thời gian;
- dùng `BigDecimal` và `Currency` để tính tiền.

Mỗi kiểu được tham chiếu có thể tạo ra một mối liên hệ cần được quản lý. Nếu kiểu thay đổi chữ ký, semantics hoặc hành vi, lớp sử dụng nó có thể cần thay đổi theo.

Số kiểu được sử dụng thường được tính theo **số kiểu khác nhau**, không phải số lần xuất hiện. Nếu một lớp dùng `OrderRepository` ở năm phương thức, cách đếm distinct types vẫn tính một kiểu `OrderRepository`, miễn là quy tắc đo đang xét kiểu duy nhất.

Một biểu diễn đơn giản:

\[
Types(C)=\{T\mid C\text{ tham chiếu trực tiếp tới kiểu }T\}
\]

\[
TypeCount(C)=|Types(C)|
\]

Trong cách diễn giải gần với CBO:

\[
CBO(C)=|\{T\ne C\mid C\text{ có quan hệ coupling với }T\}|
\]

Đây là mô hình khái niệm. Một công cụ cụ thể có thể chỉ tính class-to-class coupling theo một số quan hệ đã chọn, hoặc loại trừ kiểu primitive, thư viện nền tảng và một số package. Không nên giả định mọi báo cáo “CBO” đều dùng cùng một tập quan hệ.

### 1.1. Số kiểu khác với số lần gọi

Giả sử `OrderService` gọi `OrderRepository.findById()` ở nhiều nhánh và gọi `OrderRepository.save()` ở nhiều nơi. Số lần gọi có thể lớn, nhưng kiểu dependency vẫn là một `OrderRepository`. Ngược lại, một lớp có thể chỉ gọi mỗi dependency một lần nhưng tham chiếu tới rất nhiều kiểu khác nhau.

Hai cách nhìn trả lời hai câu hỏi khác nhau:

- **Distinct type count/CBO:** lớp biết và phụ thuộc vào bao nhiêu kiểu khác nhau?
- **Số lần gọi hoặc tần suất sử dụng:** lớp sử dụng dependency đó thường xuyên đến mức nào?

Một dependency được dùng một lần trong đường xử lý cốt lõi vẫn có thể rất quan trọng. Số lần gọi không thay thế cho việc hiểu semantics và phạm vi ảnh hưởng.

## 2. Quan hệ nào được tính là sử dụng một kiểu?

Để đếm nhất quán, nhóm cần thống nhất kiểu quan hệ nào tạo coupling. Một chính sách phân tích tĩnh có thể xem xét các nhóm sau.

| Vị trí tham chiếu | Ví dụ | Có thể tính? |
|---|---|---|
| Field/attribute | `private OrderRepository orders;` | Có |
| Tham số method/constructor | `place(CreateOrderCommand command)` | Có |
| Giá trị trả về | `OrderReceipt getReceipt()` | Có |
| Biến cục bộ | `PaymentRequest request = ...` | Có, nếu quy tắc tính local type |
| Generic argument | `List<OrderLine>`, `Optional<Customer>` | Có thể tính cả kiểu generic và kiểu tham số |
| Kế thừa/implements | `extends BaseService`, `implements PaymentPort` | Có |
| Annotation | `@Transactional`, `@JsonProperty` | Tùy công cụ và mục tiêu đo |
| Exception | `throws PaymentDeclined` hoặc bắt `SdkException` | Có thể tính |
| Lời gọi static | `MoneyFormatter.format(...)` | Có thể tính nếu đo dependency qua method call |
| Import không được sử dụng | `import com.example.LegacyMapper;` nhưng không tham chiếu | Không nên tính là coupling thực tế |

Với kiểu generic, cần xác định có đếm cả raw type và nested argument hay không. Ví dụ `Map<CustomerId, List<OrderLine>>` có thể được tính là `Map`, `CustomerId`, `List` và `OrderLine`, hoặc chỉ tính một số kiểu theo cấu hình công cụ. Điều quan trọng là quy tắc nhất quán giữa các phiên đo.

### 2.1. Import không đồng nghĩa với dependency đang được sử dụng

Một dòng `import` chỉ giúp compiler phân giải tên kiểu. Import có thể không được dùng, hoặc wildcard import có thể che khuất số kiểu thực tế. Do đó, đếm số dòng import không phải cách đo coupling đáng tin cậy.

Ngược lại, một dependency có thể xuất hiện qua fully qualified name hoặc lời gọi static mà không có import tường minh. Nên dùng phân tích AST hoặc công cụ phân tích bytecode/source thay vì đếm văn bản.

### 2.2. Kiểu nền tảng và kiểu nội bộ

Một lớp dùng `String`, `UUID`, `Instant`, `BigDecimal` và `List` không nhất thiết có cùng rủi ro với lớp dùng năm SDK type của năm nhà cung cấp. Các kiểu nền tảng thường ổn định, quen thuộc và có semantics tổng quát. Các kiểu SDK có thể mang giao thức, trạng thái, vòng đời và chính sách riêng.

Có thể báo cáo riêng:

- kiểu trong cùng module;
- kiểu thuộc module nội bộ khác;
- kiểu thuộc framework hoặc thư viện bên thứ ba;
- kiểu nền tảng của ngôn ngữ/runtime.

Phân nhóm giúp người đọc hiểu nguồn coupling thay vì chỉ nhìn một con số tổng.

## 3. Ví dụ đếm distinct types trong một lớp

Xét application service sau:

```java
public final class PlaceOrderService {
    private final OrderRepository orders;
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final NotificationPort notifications;
    private final Clock clock;

    public PlaceOrderService(
        OrderRepository orders,
        InventoryPort inventory,
        PaymentGateway payments,
        NotificationPort notifications,
        Clock clock
    ) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
        this.notifications = notifications;
        this.clock = clock;
    }

    public OrderReceipt place(CreateOrderCommand command) {
        Instant now = clock.instant();
        Order order = Order.create(command, now);
        Reservation reservation = inventory.reserve(order.lines());
        PaymentOutcome payment = payments.charge(order.total());
        orders.save(order.confirm(reservation, payment));
        notifications.orderConfirmed(order.id());
        return new OrderReceipt(order.id(), payment.status());
    }
}
```

Nếu quy tắc tính kiểu gồm các kiểu được khai báo tường minh trong field, tham số, local variable, return type và các kiểu được nêu tường minh trong biểu thức của method body (không suy rộng sang mọi kiểu nằm trong chữ ký của các method được gọi), danh sách distinct types có thể gồm:

| Kiểu | Vai trò | Nhóm |
|---|---|---|
| `OrderRepository` | Lưu đơn hàng | Port nội bộ |
| `InventoryPort` | Giữ chỗ tồn kho | Port nội bộ |
| `PaymentGateway` | Thanh toán | Port nội bộ |
| `NotificationPort` | Gửi thông báo | Port nội bộ |
| `Clock` | Lấy thời gian | Java platform |
| `CreateOrderCommand` | Đầu vào use case | Kiểu ứng dụng |
| `OrderReceipt` | Kết quả use case | Kiểu ứng dụng |
| `Instant` | Thời điểm | Java platform |
| `Order` | Aggregate/domain entity | Domain |
| `Reservation` | Kết quả giữ chỗ | Kiểu ứng dụng/domain |
| `PaymentOutcome` | Kết quả thanh toán | Kiểu ứng dụng |

Theo chính sách minh họa này, `TypeCount` là 11 kiểu. Một công cụ CBO có thể báo số khác nếu nó không tính local type, không tính các kiểu nền tảng, hoặc chỉ tính quan hệ giữa class thay vì mọi type reference. Khi báo cáo, cần ghi rõ quy tắc tạo ra con số 11.

### 3.1. Đọc con số trong bối cảnh trách nhiệm

Con số 11 cho thấy lớp biết tới nhiều kiểu, nhưng chưa đủ để kết luận thiết kế kém. Năm dependency đầu là các port hoặc abstraction có trách nhiệm tương đối rõ. Một số kiểu còn lại là command, result và domain model thuộc use case. Có thể đây là một application service điều phối quy trình đặt hàng đúng vai trò của nó.

Tuy nhiên, `PlaceOrderService` cũng đang điều phối tồn kho, thanh toán, lưu đơn và thông báo. Cần xem xét liệu thông báo có thể được xử lý qua outbox/event, liệu payment và reservation có cần saga, và liệu service có đang chứa quá nhiều chính sách. Con số giúp đặt câu hỏi; phân tích trách nhiệm và luồng nghiệp vụ mới giúp quyết định.

## 4. CBO và các cách đo coupling liên quan

CBO là một chỉ số ở cấp lớp, nhưng coupling cũng có thể được xem ở cấp module/package và theo hướng phụ thuộc.

### 4.1. Fan-out và efferent coupling

**Fan-out** mô tả một thành phần phụ thuộc ra bao nhiêu thành phần khác. Ở cấp package/module, số dependency đi ra thường được gọi là **efferent coupling (Ce)**.

Ví dụ module `checkout` phụ thuộc vào `orders`, `inventory`, `payments`, `pricing` và `notifications`, thì `Ce(checkout)` có thể là 5 nếu mỗi package được tính một lần theo quy tắc của công cụ.

Fan-out cao có thể làm một module nhạy với thay đổi từ nhiều nơi. Tuy nhiên, một orchestrator use case có thể hợp lý khi điều phối nhiều port nhỏ. Cần xem dependency có ổn định, có cohesion và có được cô lập qua abstraction hay không.

### 4.2. Fan-in và afferent coupling

**Fan-in** mô tả có bao nhiêu thành phần phụ thuộc vào một thành phần. Ở cấp package/module, số dependency đi vào thường được gọi là **afferent coupling (Ca)**.

Một module API dùng chung có `Ca` cao vì nhiều module phụ thuộc vào nó. Thay đổi module đó có thể ảnh hưởng nhiều consumer, nên hợp đồng và tương thích cần được quản lý chặt.

Fan-in cao không tự động là xấu. Một module domain ổn định, có API nhỏ và cohesion tốt có thể được nhiều module sử dụng an toàn. Fan-in cao trở nên đáng lo khi module thay đổi thường xuyên, có trách nhiệm quá rộng hoặc không có quy trình versioning.

### 4.3. Instability không phải là số lượng dependency

Một chỉ số package-level thường dùng là Instability:

\[
I=\frac{Ce}{Ca+Ce}
\]

Trong đó `Ce` là số dependency đi ra và `Ca` là số dependency đi vào theo quy tắc đo của công cụ. Khi cả hai bằng 0, chỉ số không xác định; công cụ có thể hiển thị giá trị đặc biệt hoặc bỏ qua package.

- `I` gần 0: package có nhiều dependency đi vào so với dependency đi ra; thay đổi package có thể ảnh hưởng nhiều consumer.
- `I` gần 1: package phụ thuộc ra nhiều nơi và ít consumer phụ thuộc vào nó; package có thể dễ thay đổi hơn về mặt cấu trúc, nhưng cũng có nhiều nguồn thay đổi tác động tới nó.

`I` đo tỷ lệ hướng phụ thuộc, không đo trực tiếp số kiểu được sử dụng, độ phức tạp hay xác suất lỗi. Hai package có cùng `I` có thể có số dependency tuyệt đối rất khác nhau. Ví dụ `Ca=1, Ce=9` và `Ca=10, Ce=90` đều có `I=0.9`, nhưng quy mô và rủi ro vận hành không giống nhau.

### 4.4. Không trộn lẫn các cấp đo

| Chỉ số | Cấp thường dùng | Câu hỏi |
|---|---|---|
| Distinct type count / CBO | Class | Lớp này phụ thuộc vào bao nhiêu kiểu/lớp khác? |
| Fan-out / Ce | Package hoặc module | Thành phần này phụ thuộc ra bao nhiêu thành phần khác? |
| Fan-in / Ca | Package hoặc module | Có bao nhiêu thành phần phụ thuộc vào thành phần này? |
| Instability `I` | Package hoặc module | Hướng phụ thuộc vào/ra cân bằng như thế nào? |
| Dependency cycles | Package/module graph | Có nhóm thành phần phụ thuộc vòng không? |

Không nên so sánh CBO của một class với `Ce` của một package như thể chúng cùng đơn vị. Một class có CBO cao có thể nằm trong package có Ce thấp nếu các kiểu đó cùng thuộc một package; một package có Ce cao có thể chứa nhiều class với CBO thấp.

## 5. Cùng một số lượng kiểu nhưng mức coupling khác nhau

Con số tổng không thể hiện mức độ rủi ro của từng dependency. Hãy so sánh hai lớp cùng tham chiếu bốn kiểu.

```java
final class InvoiceFormatter {
    private final Clock clock;
    private final Locale locale;
    private final Currency currency;
    private final NumberFormatFactory formats;
}
```

```java
final class PaymentProcessor {
    private final VendorPaymentClient client;
    private final VendorPaymentRequest request;
    private final VendorPaymentStatus status;
    private final VendorPaymentExceptionMapper exceptionMapper;
}
```

Hai ví dụ đều có bốn type references theo cách đếm đơn giản. Nhưng lớp thứ nhất sử dụng các kiểu nền tảng hoặc abstraction tương đối ổn định. Lớp thứ hai gắn trực tiếp với mô hình của một nhà cung cấp; thay SDK có thể làm thay đổi cả request, status và lỗi.

Số lượng không cho biết:

- dependency có phải implementation cụ thể hay abstraction;
- dependency có ổn định hay thường xuyên thay đổi;
- dependency thuộc cùng module hay nhà cung cấp ngoài;
- dependency có nằm trên đường xử lý cốt lõi hay chỉ phục vụ một nhánh tùy chọn;
- một dependency có làm lộ nhiều semantics hoặc lifecycle hay không.

Vì vậy, có thể phân nhóm hoặc gán trọng số rủi ro trong phân tích nội bộ, nhưng phải công bố cách tính. Một điểm số có trọng số không còn là CBO chuẩn; nó là chỉ số tùy biến của nhóm và không nên so sánh trực tiếp với công cụ khác.

## 6. Giới hạn của chỉ số số kiểu/CBO

Số kiểu được sử dụng là một phép đo cấu trúc hữu ích, nhưng có nhiều giới hạn quan trọng.

### 6.1. Không đo mức độ ổn định của dependency

Một lớp phụ thuộc vào năm interface ổn định có thể ít rủi ro hơn lớp phụ thuộc vào hai concrete SDK type thay đổi thường xuyên. CBO đếm số quan hệ, không đánh giá khả năng dependency thay đổi hoặc mức độ ảnh hưởng khi thay đổi.

Để hiểu rủi ro, cần xem owner, release cadence, API compatibility, lịch sử thay đổi và khả năng thay thế của từng dependency.

### 6.2. Không đo độ sâu hoặc độ phức tạp của hợp đồng

Một kiểu `PaymentGateway` có thể che giấu một hợp đồng đơn giản hoặc một state machine phức tạp với nhiều trạng thái, timeout, retry và reconciliation. Cả hai chỉ được tính là một kiểu.

Ngược lại, một DTO có nhiều nested types nhưng chỉ mang dữ liệu bất biến có thể tạo nhiều type references mà không làm caller phụ thuộc vào nhiều hành vi.

### 6.3. Không đo tần suất hay mức độ quan trọng lúc chạy

Static coupling metric không cho biết dependency được gọi một lần mỗi ngày hay hàng nghìn lần mỗi giây. Nó cũng không cho biết dependency có nằm trên critical path, có gây latency tail hoặc làm toàn bộ request thất bại khi unavailable hay không.

Muốn đánh giá runtime coupling, cần bổ sung distributed tracing, service map, latency, error rate, availability và incident history.

### 6.4. Không đo semantic coupling

Hai module có thể không import bất kỳ class nào của nhau nhưng vẫn phụ thuộc vào cùng một quy ước ẩn: chuỗi trạng thái, tên cột database, cấu hình môi trường, format timestamp hoặc thứ tự xử lý event. Số kiểu tham chiếu có thể thấp nhưng thay đổi ngữ nghĩa vẫn gây tác động dây chuyền.

Ví dụ, hai service cùng đọc `orders.status` trực tiếp qua database dùng chung. Không có type reference trực tiếp giữa chúng, nhưng cả hai phụ thuộc vào schema và ý nghĩa của cột trạng thái. CBO ở source code có thể không phát hiện mối liên hệ đó.

### 6.5. Không đo temporal và availability coupling đầy đủ

Một lớp chỉ tham chiếu một `WorkflowCoordinator` có thể bị phụ thuộc vào thứ tự gọi và thời điểm sẵn sàng của nhiều service phía sau. CBO thấy một kiểu, nhưng runtime dependency graph có thể rất rộng.

Tương tự, một facade duy nhất có thể gọi đồng bộ nhiều dịch vụ; số kiểu của caller thấp nhưng availability coupling vẫn cao. Cần đọc hợp đồng và trace qua nhiều tầng để hiểu điều đó.

### 6.6. Bỏ sót dependency động và cấu hình

Reflection, dependency injection bằng tên bean, service locator, plugin registry, dynamic class loading, script, environment variable và cấu hình route có thể tạo quan hệ lúc chạy không thể thấy đầy đủ từ type reference tĩnh.

Một module có thể gọi service khác qua chuỗi URL hoặc topic name; CBO không nhất thiết ghi nhận service đó như một class dependency.

### 6.7. Đếm kiểu không phản ánh cohesion

Một lớp có ít dependency vẫn có thể chứa nhiều trách nhiệm không liên quan. Một lớp có nhiều dependency có thể là orchestrator được thiết kế để phối hợp một use case có ranh giới rõ.

Đánh giá cohesion cần xem các method có cùng phục vụ một mục đích hay không, dữ liệu và quy tắc có gắn kết hay không, và lý do thay đổi của lớp có thống nhất không. Không thể kết luận cohesion chỉ từ CBO.

### 6.8. Công cụ có thể đếm khác nhau

Các công cụ khác nhau có thể:

- tính hoặc loại trừ kiểu nền tảng;
- tính field, parameter, local variable và return type khác nhau;
- tính quan hệ kế thừa, annotation, exception hoặc method call;
- tính nested generic types hay chỉ raw types;
- tính dependency trực tiếp hay bắc cầu;
- phân tích source code, bytecode hoặc dependency graph của build.

Vì vậy, một ngưỡng như “CBO trên 10 là xấu” không có ý nghĩa phổ quát nếu chưa biết công cụ, ngôn ngữ, quy tắc đếm và loại module đang được đánh giá.

## 7. Đọc chỉ số bằng ví dụ so sánh

Giả sử báo cáo phân tích cho ba lớp:

| Lớp | Distinct type count | Nhận xét ban đầu |
|---|---:|---|
| `Money` | 4 | Có thể hợp lý nếu các kiểu đều phục vụ biểu diễn giá trị |
| `OrderApplicationService` | 12 | Cần xem đây là orchestrator có chủ đích hay đang ôm nhiều trách nhiệm |
| `LegacyPaymentManager` | 5 | Con số không cao nhưng có thể rủi ro nếu phụ thuộc trực tiếp vào SDK và shared database |

Không nên xếp hạng ba lớp chỉ theo con số. Hãy mở danh sách dependency của từng lớp và hỏi:

1. Kiểu nào thuộc hợp đồng ổn định, kiểu nào là implementation cụ thể?
2. Dependency nào thay đổi thường xuyên hoặc thuộc quyền sở hữu của nhóm khác?
3. Dependency nào có nhiều consumer và cần quản lý compatibility?
4. Dependency nào nằm trên đường xử lý cốt lõi?
5. Có quan hệ ẩn qua database, message, cấu hình hoặc thứ tự gọi không?
6. Các kiểu được dùng có cùng phục vụ một trách nhiệm không?

### 7.1. So sánh theo danh sách dependency

Một báo cáo tốt không chỉ ghi `CBO = 12`. Nó nên cho thấy danh sách kiểu, nguồn và quan hệ được tính. Ví dụ:

| Dependency | Nguồn | Quan hệ | Mức cần xem xét |
|---|---|---|---|
| `OrderRepository` | Port nội bộ | Constructor/field | Thấp nếu hợp đồng ổn định |
| `InventoryPort` | Port nội bộ | Constructor/field | Xem semantics reservation và lỗi |
| `PaymentGateway` | Port nội bộ | Constructor/field | Xem idempotency và outcome unknown |
| `VendorPaymentClient` | SDK bên ngoài | Method body | Cao nếu lộ ngoài adapter |
| `VendorPaymentStatus` | SDK bên ngoài | Return mapping | Cao nếu được lưu hoặc công bố trực tiếp |
| `Clock` | Java platform | Constructor/field | Thường ổn định, dễ thay thế trong test |

Danh sách này giúp tìm nguyên nhân của coupling. Nếu SDK type xuất hiện trong application layer, có thể cần adapter. Nếu nhiều dependency đều là port nhỏ và ổn định, số lượng cao chưa chắc cần refactor.

## 8. Kết hợp số kiểu với các bằng chứng khác

Để đánh giá coupling có ý nghĩa, hãy dùng nhiều góc nhìn thay vì một điểm số.

| Bằng chứng | Điều nó bổ sung |
|---|---|
| CBO/distinct type count | Số kiểu/lớp phụ thuộc trực tiếp |
| Fan-in/Ca | Số consumer phụ thuộc vào package/module |
| Fan-out/Ce | Số package/module mà thành phần phụ thuộc ra |
| Dependency graph và cycle detection | Hướng phụ thuộc, vòng phụ thuộc và cụm kết nối |
| Change history | Các file/module thường thay đổi cùng nhau |
| Ownership và release cadence | Khả năng phối hợp khi dependency thay đổi |
| Contract tests | Khả năng thay thế implementation mà không phá caller |
| Distributed traces | Dependency runtime, latency và critical path |
| Incident/SLO data | Phạm vi ảnh hưởng và availability coupling |
| Cohesion/responsibility review | Các kiểu có phục vụ cùng một mục đích hay không |

### 8.1. Change coupling

Nếu hai module thường xuyên phải sửa cùng nhau trong các pull request dù không có dependency type trực tiếp, có thể tồn tại coupling ngữ nghĩa hoặc hợp đồng ẩn. Change history giúp phát hiện mối quan hệ này. Tuy nhiên, cùng thay đổi không chứng minh một module gây ra thay đổi ở module kia; có thể cả hai cùng phản ứng với một yêu cầu nghiệp vụ lớn.

### 8.2. Dependency graph

Đồ thị phụ thuộc cho thấy hướng và cấu trúc của các quan hệ. Một nhóm module tạo chu trình có thể khó kiểm thử và phát hành độc lập. Một module trung tâm có fan-in cao có thể là hợp đồng dùng chung quan trọng hoặc một điểm phụ thuộc quá rộng.

### 8.3. Runtime trace

Trace xác định các lời gọi xảy ra trong một request thực tế, bao gồm dependency qua gateway hoặc service discovery mà source-level CBO không thể nhìn thấy. Kết hợp trace với dependency graph giúp phân biệt dependency có tồn tại ở compile time với dependency thực sự nằm trên đường xử lý.

## 9. Dùng chỉ số để tìm nơi cần xem xét, không đặt mục tiêu giảm số bằng mọi giá

Khi một lớp có CBO cao, không nên lập tức tách nó thành nhiều interface hoặc chuyển từng lời gọi sang một service mới. Trước tiên, hãy xem danh sách dependency và lý do lớp cần biết chúng.

Một số hướng xử lý có thể phù hợp:

- **Giữ dependency qua port:** nếu application service phụ thuộc trực tiếp SDK, đặt port theo khả năng ứng dụng và chuyển SDK vào adapter.
- **Thu hẹp hợp đồng:** thay interface quá rộng bằng các port nhỏ theo capability mà caller thực sự cần.
- **Tách trách nhiệm:** nếu lớp có nhiều nhóm dependency phục vụ các lý do thay đổi khác nhau, tách use case hoặc domain service có cohesion rõ.
- **Ẩn kiểu dữ liệu nội bộ:** không đưa entity, provider DTO hoặc framework type vào public signature.
- **Loại dependency không cần thiết:** xóa import, field, parameter hoặc service không còn được dùng.
- **Giữ orchestrator có chủ đích:** nếu một use case thực sự phải phối hợp nhiều port, không cần tách chỉ để làm đẹp con số.

### 9.1. Ví dụ giảm coupling có ý nghĩa

Trước khi tách, `CheckoutService` trực tiếp sử dụng `StripeClient`, `PaymentIntentCreateParams`, `PaymentIntent`, `StripeException` và `RequestOptions`. Những kiểu này khiến use case hiểu SDK.

Sau khi tạo `PaymentGateway`, `PaymentRequest`, `PaymentOutcome` và error contract do ứng dụng sở hữu, các kiểu Stripe chỉ còn xuất hiện trong `StripePaymentGateway`. CBO của `CheckoutService` có thể giảm hoặc thay đổi theo cách công cụ đếm, nhưng lợi ích chính là dependency đã được đặt sau một hợp đồng ổn định và có thể thay thế.

### 9.2. Ví dụ giảm số nhưng làm thiết kế xấu hơn

Nếu gom mười dependency vào một `ApplicationFacade` có hàng trăm phương thức, caller có thể chỉ tham chiếu một kiểu. Type count giảm nhưng facade trở thành điểm tập trung lớn, có thể chứa nhiều trách nhiệm và làm thay đổi ở một capability ảnh hưởng các caller khác.

Tương tự, dùng `Object`, `Map<String, Object>` hoặc `String` làm tham số để tránh khai báo nhiều kiểu không loại bỏ coupling ngữ nghĩa. Nó chỉ làm hợp đồng yếu hơn, khó kiểm tra và dễ sai lúc chạy.

## 10. Đặt ngưỡng và theo dõi xu hướng

Một tổ chức có thể đặt ngưỡng cảnh báo cho CBO hoặc type count, nhưng ngưỡng nên được hiệu chỉnh theo codebase.

Các nguyên tắc hữu ích:

- So sánh các lớp cùng vai trò và cùng tầng kiến trúc.
- Theo dõi xu hướng của một lớp qua nhiều phiên bản thay vì chỉ nhìn snapshot.
- Dùng ngưỡng để yêu cầu review hoặc giải thích, không tự động kết luận code xấu.
- Ghi rõ công cụ, phiên bản, phạm vi package và quy tắc đếm.
- Tách dependency nội bộ, nền tảng và bên thứ ba nếu điều đó giúp diễn giải.
- Ưu tiên hotspot có thay đổi thường xuyên, nhiều lỗi hoặc nhiều consumer bị ảnh hưởng.
- Không đặt mục tiêu giảm CBO nếu việc giảm làm tăng abstraction không cần thiết hoặc che giấu semantics.

Ví dụ, nhóm có thể cảnh báo khi class vượt ngưỡng nội bộ đã thống nhất, sau đó yêu cầu người viết PR giải thích nhóm dependency và lý do trách nhiệm. Ngưỡng đó là chính sách của dự án, không phải quy luật chung cho mọi ngôn ngữ hoặc mọi kiến trúc.

## 11. Quy trình phân tích số kiểu được sử dụng

Khi review một lớp hoặc module, thực hiện theo trình tự:

1. **Xác định đơn vị đo.** Đang phân tích class, package hay module?
2. **Chọn quy tắc đếm.** Bao gồm những quan hệ nào: field, parameter, return, local, generic, inheritance, annotation, exception hay method call?
3. **Đếm distinct types.** Không nhầm số import hoặc số lần gọi với số kiểu khác nhau.
4. **Phân loại nguồn dependency.** Nội bộ, nền tảng, framework, SDK hoặc hệ thống ngoài.
5. **Đọc chữ ký và vai trò.** Kiểu nào thuộc hợp đồng, kiểu nào là implementation bị lộ?
6. **Xem hướng phụ thuộc.** Bổ sung fan-in, fan-out, Ca, Ce và dependency graph ở cấp phù hợp.
7. **Kiểm tra coupling ẩn.** Xem database schema, event, cấu hình, shared state, thứ tự gọi và runtime traces.
8. **Đối chiếu lịch sử thay đổi.** Xem các dependency có thường xuyên thay đổi cùng nhau hoặc gây incident không.
9. **Chọn hành động theo nguyên nhân.** Giữ, thay port, thu hẹp hợp đồng, tách trách nhiệm hoặc không thay đổi nếu cấu trúc hiện tại hợp lý.
10. **Theo dõi sau refactor.** Xác nhận test, khả năng thay thế và phạm vi thay đổi thực tế được cải thiện.

Một báo cáo phân tích nên ghi ít nhất: đơn vị đo, công cụ và phiên bản, quy tắc đếm, giá trị metric, danh sách dependency chính, nhận định rủi ro và lý do đề xuất hành động. Con số không có phương pháp đo đi kèm rất dễ bị diễn giải sai.

## 12. Những câu hỏi cần đặt ra khi đọc một báo cáo coupling

- Số được báo cáo là distinct type count, CBO, fan-out hay một metric tùy biến?
- Kiểu nền tảng và kiểu thư viện ngoài có được tính giống nhau không?
- Công cụ có tính nested generic types, local variables và method calls không?
- Dependency có phải interface ổn định hay concrete implementation?
- Một dependency có thể che giấu nhiều dịch vụ hoặc trách nhiệm phía sau không?
- Có coupling qua database, event schema, global config hoặc thời điểm gọi mà metric bỏ sót không?
- Lớp có nhiều dependency vì một use case thống nhất hay vì nhiều lý do thay đổi không liên quan?
- Có bằng chứng từ change history, contract test, trace hoặc incident hỗ trợ nhận định không?
- Đề xuất giảm metric có cải thiện khả năng thay đổi, kiểm thử và thay thế thực sự không?

## 13. Kết luận

Số kiểu được sử dụng và CBO cung cấp một tín hiệu cấu trúc: chúng cho biết một lớp tham chiếu tới bao nhiêu kiểu hoặc lớp khác theo quy tắc đo đã chọn. Chúng giúp tìm lớp có nhiều dependency trực tiếp, so sánh xu hướng và xác định nơi cần xem xét hợp đồng hoặc trách nhiệm.

Tuy nhiên, một con số không cho biết dependency ổn định đến đâu, có phải abstraction hay implementation, nằm trên critical path hay không, hoặc có coupling ngữ nghĩa và thời gian ẩn phía sau hay không. Fan-in, fan-out, dependency graph, change history, contract tests và runtime traces bổ sung những góc nhìn khác.

Hãy dùng metric để đặt câu hỏi và hướng việc review, không dùng nó làm mục tiêu tối ưu độc lập. Chỉ refactor khi đã xác định nguyên nhân: kiểu SDK bị lộ, hợp đồng quá rộng, trách nhiệm không cohesion hoặc dependency không cần thiết. Thiết kế liên kết lỏng được đánh giá qua khả năng thay đổi và thay thế với tác động có kiểm soát; số lượng kiểu chỉ là một phần bằng chứng cho kết luận đó.
