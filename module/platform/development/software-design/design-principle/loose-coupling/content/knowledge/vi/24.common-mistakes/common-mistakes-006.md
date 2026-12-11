# Dùng kiểu dữ liệu quá chung khiến hợp đồng chỉ còn quy ước ngầm

Một hợp đồng cộng tác tốt cần cho caller biết dữ liệu có ý nghĩa gì, thao tác mong đợi điều gì và kết quả được diễn giải ra sao. Tuy nhiên, nhiều API dùng kiểu dữ liệu quá chung như Object, Map<String, Object>, String, List<Object> hoặc một tập primitive không có tên miền. Chữ ký phương thức vẫn ngắn và có vẻ linh hoạt, nhưng phần lớn ý nghĩa bị đẩy ra ngoài kiểu dữ liệu.

Ví dụ, một phương thức nhận Map<String, Object> có thể yêu cầu caller tự biết rằng khóa customerId phải có mặt, amount phải là số nguyên tính theo cent, currency phải là mã ISO và priority chỉ nhận một vài chuỗi đặc biệt. Những điều kiện này không được thể hiện trong chữ ký. Caller phải đọc tài liệu, mã nguồn hoặc thử chạy để biết cách gọi đúng.

Đó là **hợp đồng ngầm**: hai thành phần có vẻ chỉ trao đổi một kiểu chung, nhưng thực tế dựa vào các quy ước không được compiler hoặc schema kiểm tra đầy đủ. Khi một bên đổi tên khóa, đổi đơn vị hoặc thêm giá trị mới, lỗi có thể xuất hiện ở runtime hoặc lan sang nhiều consumer.

Thiết kế liên kết lỏng cần hợp đồng vừa đủ và có ngữ nghĩa rõ. Kiểu dữ liệu có tên, record, value object, enum, sealed interface và schema được quản lý giúp biểu diễn điều caller được phép gửi và nhận. Mục tiêu không phải tạo một class cho mọi giá trị, mà là đặt ranh giới kiểu ở nơi ngữ nghĩa, tính hợp lệ hoặc khả năng tiến hóa cần được bảo vệ.

## 1. Kiểu quá chung che giấu hợp đồng thực sự

Xem một API xử lý yêu cầu hoàn tiền:

~~~java
interface RefundService {
    Map<String, Object> refund(Map<String, Object> request);
}
~~~

Caller phải tự suy ra cấu trúc:

~~~java
Map<String, Object> request = new HashMap<>();
request.put("paymentId", "PAY-102");
request.put("amount", 4900L);
request.put("currency", "VND");
request.put("reason", "CUSTOMER_REQUEST");

Map<String, Object> result = refundService.refund(request);
String status = (String) result.get("status");
~~~

Chữ ký không cho biết:

- paymentId là ID nội bộ hay mã của nhà cung cấp.
- amount tính theo đơn vị nhỏ nhất hay đơn vị hiển thị.
- currency có được phép là bất kỳ chuỗi nào không.
- reason là văn bản tự do hay một mã được kiểm soát.
- Trường nào bắt buộc, trường nào tùy chọn.
- Kết quả có thể chứa những trạng thái nào.
- Trường hợp timeout có được xem là thất bại hay chưa xác định.

Một consumer có thể gửi 4900.0, consumer khác gửi 4900, và consumer thứ ba gửi chuỗi "4900". Lỗi kiểu chỉ được phát hiện khi code ép kiểu hoặc khi adapter gửi request ra ngoài.

Kiểu dữ liệu chung làm giảm thông tin mà compiler có thể kiểm tra. Nó cũng khiến IDE khó gợi ý trường, refactor đổi tên không an toàn và tài liệu dễ lệch khỏi implementation.

## 2. Dùng hợp đồng có cấu trúc và tên theo miền

Có thể biểu diễn request bằng record:

~~~java
public record RefundRequest(
        PaymentReference payment,
        Money amount,
        RefundReason reason,
        String idempotencyKey) {
}
~~~

Kết quả có thể là một kiểu riêng:

~~~java
public sealed interface RefundResult {
    record Accepted(RefundReference reference)
            implements RefundResult {}

    record Rejected(RefundRejectionReason reason)
            implements RefundResult {}

    record OutcomeUnknown()
            implements RefundResult {}
}
~~~

Chữ ký trở nên tự mô tả:

~~~java
interface RefundPort {
    RefundResult refund(RefundRequest request);
}
~~~

Caller biết cần cung cấp payment reference, money, reason và idempotency key. Consumer phải xử lý các dạng kết quả đã công bố. Compiler có thể kiểm tra kiểu tham số và hỗ trợ xử lý các nhánh của sealed hierarchy.

Hợp đồng có cấu trúc cũng tạo điểm chuyển đổi rõ ràng. Adapter có thể ánh xạ RefundRequest sang payload của nhà cung cấp và chuyển response bên ngoài thành RefundResult, giữ DTO hoặc mã trạng thái của đối tác ở biên tích hợp.

## 3. Nhận diện các kiểu dữ liệu quá chung

Một số dạng thường xuất hiện:

| Kiểu quá chung | Quy ước ngầm thường bị che giấu | Hướng thiết kế rõ hơn |
|---|---|---|
| Object | Caller phải biết object thực tế thuộc class nào | Kiểu cụ thể, interface hoặc sealed hierarchy |
| Map<String, Object> | Tên khóa, kiểu giá trị, trường bắt buộc và nullability | Record/DTO hoặc schema có kiểm tra |
| String cho mọi ID | Không phân biệt order ID, customer ID, token hoặc mã ngoài | Value object hoặc kiểu ID riêng |
| String cho trạng thái | Danh sách giá trị hợp lệ và chuyển trạng thái không rõ | Enum hoặc sealed result |
| long cho mọi số tiền | Đơn vị, currency, dấu và độ chính xác bị ẩn | Money có currency và quy tắc |
| boolean cho nhiều ý nghĩa | true/false không cho biết trạng thái cụ thể | Enum hoặc kết quả có tên |
| List<Object> | Các phần tử có thể khác kiểu và thứ tự có thể là quy ước | List<SpecificType> hoặc kiểu phần tử có cấu trúc |
| Mảng vị trí | Ý nghĩa của từng vị trí chỉ có trong tài liệu | Record với tên trường |
| JSON không schema | Consumer tự đoán cấu trúc và giá trị | Schema versioned và validation |

Không phải lúc nào kiểu chung cũng sai. Object có thể cần trong một framework hoặc thư viện tổng quát; Map phù hợp cho dữ liệu key-value thực sự mở; String phù hợp với văn bản tự do. Vấn đề xuất hiện khi một kiểu chung đang mang ý nghĩa miền cụ thể nhưng ý nghĩa đó không được thể hiện.

## 4. Tránh dùng String cho mọi định danh

Một phương thức như sau rất dễ gọi sai:

~~~java
void transfer(String sourceId, String destinationId, String customerId);
~~~

Cả ba tham số đều là String. Caller có thể truyền nhầm thứ tự mà compiler không phát hiện:

~~~java
transfer(customerId, sourceId, destinationId);
~~~

Dùng kiểu định danh riêng:

~~~java
public record AccountId(String value) {}
public record CustomerId(String value) {}

interface AccountTransfer {
    TransferResult transfer(
            AccountId source,
            AccountId destination,
            CustomerId requestedBy);
}
~~~

Compiler sẽ phát hiện nếu caller truyền CustomerId vào vị trí cần AccountId.

Value object có thể kiểm tra định dạng và bất biến:

~~~java
public record AccountId(String value) {
    public AccountId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "AccountId must not be blank");
        }
    }
}
~~~

Kiểu riêng hữu ích khi hai giá trị có cùng biểu diễn vật lý nhưng khác ý nghĩa, quyền sở hữu hoặc vòng đời. Không cần tạo wrapper cho mọi chuỗi nội bộ nếu không có nguy cơ nhầm lẫn hoặc quy tắc cần bảo vệ.

Đặc biệt, không nên dùng một String id để trộn ID nội bộ, ID đối tác và correlation ID. Chúng có thể có định dạng giống nhau nhưng phạm vi và cách sử dụng khác nhau.

## 5. Làm rõ tiền tệ, đơn vị và số đo

Kiểu primitive không thể tự nói lên đơn vị. Ví dụ:

~~~java
void charge(String accountId, long amount);
~~~

Caller không biết amount là đồng, cent, minor unit, số tiền trước thuế hay sau thuế. Một lỗi chia hoặc nhân 100 có thể làm sai giá trị mà không gây lỗi biên dịch.

Có thể dùng value object:

~~~java
public record Money(
        long minorUnits,
        Currency currency) {

    public Money {
        Objects.requireNonNull(currency);
    }
}
~~~

Hợp đồng thể hiện rõ:

~~~java
PaymentResult charge(AccountId account, Money amount);
~~~

Tương tự, các đại lượng khác nên thể hiện đơn vị nếu việc nhầm lẫn có thể gây lỗi:

- Duration thay cho long timeout.
- Distance hoặc kiểu có đơn vị thay cho double distance.
- Percentage thay cho double rate.
- Temperature có đơn vị rõ thay cho một số không tên.
- PageSize và PageNumber thay cho hai số nguyên không phân biệt.

Không nhất thiết phải tự xây dựng một thư viện đơn vị đo lớn. Có thể dùng kiểu chuẩn của Java như Duration, Instant, Currency, hoặc tạo value object nhỏ ở nơi miền cần bảo vệ đơn vị và miền giá trị.

## 6. Dùng enum cho tập giá trị đóng, nhưng quản lý khả năng mở rộng

Một trường String status thường cho phép mọi giá trị:

~~~java
record PaymentView(String paymentId, String status) {}
~~~

Consumer có thể viết:

~~~java
if (view.status().equals("SUCCEEDED")) {
    // ...
}
~~~

Nếu provider đổi thành SUCCESS hoặc thêm REVERSED, logic có thể bỏ sót trường hợp.

Khi tập giá trị được kiểm soát, enum làm rõ hợp đồng:

~~~java
enum PaymentStatus {
    PENDING,
    AUTHORIZED,
    CAPTURED,
    DECLINED,
    REVERSED
}

record PaymentView(
        PaymentReference reference,
        PaymentStatus status) {}
~~~

Tuy nhiên, enum trong một thư viện hoặc wire contract cũng là một cam kết. Thêm giá trị enum có thể làm consumer cũ lỗi nếu họ giả định chỉ có các giá trị hiện tại hoặc deserialize theo danh sách cố định. Với hệ thống phân tán, cần quy định cách xử lý unknown value, version schema và khả năng tương thích.

Nếu consumer cần phân biệt giá trị đã biết và chưa biết, có thể giữ mã ngoài dưới dạng kiểu có cấu trúc:

~~~java
sealed interface ExternalStatus {
    record Known(PaymentStatus value)
            implements ExternalStatus {}

    record Unknown(String rawValue)
            implements ExternalStatus {}
}
~~~

Không nên ánh xạ một trạng thái chưa biết thành DECLINED hoặc SUCCESS chỉ để tránh lỗi parse. Giá trị chưa biết cần được xử lý theo chính sách an toàn và có thể quan sát.

## 7. Thay boolean mơ hồ bằng kết quả có tên

Boolean thường phù hợp cho câu hỏi có/không đơn giản. Nhưng nó yếu khi đại diện nhiều trạng thái hoặc kết quả nghiệp vụ.

Ví dụ:

~~~java
boolean processPayment(PaymentRequest request);
~~~

false có thể có nghĩa là bị từ chối, timeout, lỗi xác thực, hệ thống tạm ngừng hoặc request không hợp lệ. Caller không thể chọn hành động phù hợp.

Dùng kết quả có tên:

~~~java
sealed interface PaymentResult {
    record Approved(PaymentReference reference)
            implements PaymentResult {}

    record Declined(DeclineReason reason)
            implements PaymentResult {}

    record PendingReview()
            implements PaymentResult {}

    record OutcomeUnknown()
            implements PaymentResult {}
}
~~~

Consumer có thể xử lý từng trường hợp:

~~~java
switch (result) {
    case PaymentResult.Approved approved ->
            completeOrder(approved.reference());
    case PaymentResult.Declined declined ->
            rejectOrder(declined.reason());
    case PaymentResult.PendingReview ignored ->
            markForReview();
    case PaymentResult.OutcomeUnknown ignored ->
            scheduleReconciliation();
}
~~~

Tên nhánh biểu đạt ý nghĩa và giúp người đọc hiểu hành vi. Boolean vẫn phù hợp cho isExpired(), hasPermission() hoặc isEmpty() nếu chỉ có hai trạng thái và không cần thêm lý do.

## 8. Thay Map bằng record hoặc kiểu có schema

Map<String, Object> hữu ích khi cấu trúc thật sự mở, ví dụ metadata do plugin tự định nghĩa hoặc thuộc tính mở rộng. Nhưng nếu các khóa đã được biết trước và ổn định, record thường là lựa chọn tốt hơn.

Hợp đồng map:

~~~java
Map<String, Object> createUser(
        Map<String, Object> attributes);
~~~

Hợp đồng có kiểu:

~~~java
public record CreateUserRequest(
        EmailAddress email,
        DisplayName displayName,
        Locale preferredLocale) {
}

public record CreateUserResult(
        UserId userId,
        UserStatus status) {
}

interface UserRegistration {
    CreateUserResult create(CreateUserRequest request);
}
~~~

Record giúp compiler kiểm tra kiểu và IDE hỗ trợ đổi tên trường. Constructor có thể kiểm tra trường bắt buộc. Tài liệu API cũng có thể mô tả từng thành phần rõ ràng.

Nếu một phần dữ liệu thực sự mở rộng, có thể kết hợp trường có kiểu với map mở rộng có chủ đích:

~~~java
public record PluginCommand(
        CommandName name,
        Map<String, JsonValue> extensionAttributes) {
}
~~~

Ở đây, phần mở rộng được công bố rõ là extension data; các trường cốt lõi vẫn có kiểu. Cần quy định namespace, giới hạn kích thước, kiểu JSON được phép, validation và cách xử lý thuộc tính chưa biết.

Đừng để một map tổng quát trở thành nơi chứa cả trường bắt buộc, trạng thái, dữ liệu nhạy cảm và metadata không có quy tắc.

## 9. Không dùng Object hoặc List<Object> để mô hình hóa nhiều dạng kết quả

Một API có thể trả về Object vì các nhánh kết quả khác nhau:

~~~java
Object evaluate(RuleInput input);
~~~

Caller phải kiểm tra class thực tế bằng instanceof, ép kiểu hoặc reflection. Hợp đồng không cho biết những kết quả hợp lệ.

Nếu số dạng kết quả hữu hạn, dùng sealed interface:

~~~java
sealed interface RuleEvaluation {
    record Allowed(String policyId)
            implements RuleEvaluation {}

    record Denied(String reason)
            implements RuleEvaluation {}

    record NeedsApproval(String approverRole)
            implements RuleEvaluation {}
}
~~~

Nếu một collection có nhiều loại phần tử, hãy hỏi liệu chúng có cùng abstraction hay chỉ đang bị gom chung. Có thể dùng interface có ý nghĩa:

~~~java
interface AuditEntry {
    Instant occurredAt();
    ActorId actor();
}

List<AuditEntry> entries();
~~~

Hoặc một sealed hierarchy nếu tập loại được kiểm soát:

~~~java
sealed interface AuditEntry {
    record OrderCreated(
            Instant occurredAt,
            ActorId actor,
            OrderId orderId) implements AuditEntry {}

    record PaymentCaptured(
            Instant occurredAt,
            ActorId actor,
            PaymentReference payment) implements AuditEntry {}
}
~~~

Dùng List<Object> chỉ khi consumer thật sự làm việc với một tập đối tượng không đồng nhất và hợp đồng có cách diễn giải an toàn. Nếu không, kiểu phần tử nên nói lên khả năng chung mà consumer cần.

## 10. Tránh mảng vị trí và chuỗi phân cách làm hợp đồng

Mảng có thể làm hợp đồng phụ thuộc vào thứ tự:

~~~java
Object[] createInvoice();
~~~

Caller phải biết phần tử thứ 0 là mã hóa đơn, phần tử thứ 1 là tổng tiền và phần tử thứ 2 là ngày tạo. Thêm trường ở giữa có thể làm mọi consumer đọc nhầm.

Tương tự, chuỗi phân cách như:

~~~text
INV-1001|490000|VND|2026-12-11
~~~

đòi hỏi caller biết thứ tự, delimiter, escape rule và đơn vị.

Dùng record có tên trường:

~~~java
record InvoiceSummary(
        InvoiceNumber number,
        Money total,
        Instant createdAt) {}
~~~

Nếu cần trao đổi qua file hoặc mạng, serialize record thành JSON, Avro, Protobuf hoặc schema phù hợp. Định dạng wire có thể khác kiểu nội bộ, nhưng mapping phải được kiểm soát ở adapter và schema phải có quy tắc versioning.

## 11. Phân biệt dữ liệu tùy chọn, thiếu và null

Kiểu quá chung thường làm mờ sự khác nhau giữa:

- Trường không được gửi.
- Trường được gửi với giá trị null.
- Trường có giá trị rỗng.
- Trường không áp dụng.
- Trường chưa biết do phiên bản schema cũ.

Ví dụ, trong một API cập nhật hồ sơ, phone = null có thể mang nghĩa xóa số điện thoại, trong khi không có trường phone có nghĩa giữ nguyên số hiện tại. Nếu parse cả hai thành cùng một null, semantics bị mất.

Hãy mô hình hóa rõ theo giao thức. Với Java nội bộ, Optional<T> có thể biểu đạt giá trị có thể không có trong một kết quả đọc, nhưng không phải lúc nào cũng phù hợp cho field của DTO hoặc command cập nhật vì nó không tự phân biệt mọi trạng thái trên wire.

Có thể dùng kiểu trạng thái cập nhật:

~~~java
sealed interface FieldUpdate<T> {
    record Unchanged<T>() implements FieldUpdate<T> {}
    record Set<T>(T value) implements FieldUpdate<T> {}
    record Clear<T>() implements FieldUpdate<T> {}
}
~~~

Khi đó, caller thể hiện ý định giữ nguyên, đặt giá trị hoặc xóa. Với API công khai, schema cần quy định chính xác cách biểu diễn ba trường hợp này.

## 12. Generics cần ràng buộc có ý nghĩa

Generics giúp tái sử dụng cấu trúc mà vẫn giữ kiểu:

~~~java
interface Repository<T, ID> {
    Optional<T> findById(ID id);
    void save(T entity);
}
~~~

Đây có thể là abstraction hữu ích ở tầng persistence. Nhưng nếu một API nghiệp vụ chỉ nhận Object hoặc Map để tránh định nghĩa kiểu, generic không tự động giải quyết được vấn đề.

Một abstraction generic tốt thể hiện hành vi chung thật sự. Ví dụ:

~~~java
interface ResultHandler<T> {
    void handle(T result);
}
~~~

Nếu mọi consumer cần quy tắc khác nhau cho T, hoặc interface có nhiều tham số kiểu không liên quan, abstraction có thể quá tổng quát và khó đọc.

Cần xem xét:

- Kiểu tham số có giới hạn và semantics rõ không?
- Consumer có thể làm gì với T mà không ép kiểu?
- Các implementation có cùng hành vi hợp đồng không?
- Generic có che giấu một tập loại nghiệp vụ hữu hạn nên dùng sealed type không?
- API có đang cố hỗ trợ những trường hợp chưa có nhu cầu thực tế?

Không nên tạo generic framework tổng quát chỉ để tránh viết một vài record có tên.

## 13. Kiểu dữ liệu công khai phải phù hợp với ranh giới module

Một contract có thể có kiểu cụ thể nhưng vẫn tạo liên kết chặt nếu nó dùng trực tiếp class nội bộ của provider.

Ví dụ:

~~~java
public interface ShippingPort {
    InternalShippingAggregate calculate(
            InternalOrderEntity order);
}
~~~

Consumer phải phụ thuộc vào entity và aggregate nội bộ. Nếu module shipping đổi persistence hoặc cấu trúc domain, consumer có thể phải sửa.

Hợp đồng ở ranh giới nên dùng kiểu được thiết kế để công bố:

~~~java
public record ShippingQuoteRequest(
        Destination destination,
        List<PackageItem> packages) {
}

public record ShippingQuote(
        Money amount,
        Duration estimatedTransitTime) {
}

public interface ShippingQuotePort {
    ShippingQuote quote(ShippingQuoteRequest request);
}
~~~

Adapter hoặc application service chuyển giữa kiểu nội bộ và kiểu công khai. Các kiểu contract nên nằm ở module hoặc package mà consumer được phép phụ thuộc.

Không nhất thiết mọi module phải có một thư viện contract riêng. Với module trong cùng ứng dụng, package API nhỏ có thể đủ. Với giao tiếp qua mạng, schema công khai cần version và validation độc lập với entity.

## 14. Validation là phần của hợp đồng

Kiểu tĩnh chỉ kiểm tra một phần. Một record có trường int quantity vẫn có thể nhận số âm; String currency vẫn có thể chứa mã không hợp lệ; URI endpoint có thể không dùng scheme được phép.

Hãy xác định bất biến tại điểm tạo dữ liệu:

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }
    }
}
~~~

Hoặc dùng validation ở boundary:

~~~java
public record CreateOrderRequest(
        @NotNull CustomerId customerId,
        @NotEmpty List<@Valid OrderLineRequest> lines) {
}
~~~

Validation cần phân biệt dữ liệu không hợp lệ với lỗi nghiệp vụ. Không nên để DTO tự chứa mọi quy tắc nghiệp vụ; nó có thể kiểm tra cấu trúc và miền giá trị cơ bản, còn domain model chịu trách nhiệm invariant và quyết định nghiệp vụ.

Với dữ liệu đến từ hệ thống ngoài, không tin rằng chỉ vì JSON parse thành record thì semantics đã hợp lệ. Adapter cần xác thực schema, phiên bản, giá trị enum, đơn vị và nguồn gửi.

## 15. Giữ khả năng tiến hóa của hợp đồng có kiểu

Kiểu cụ thể làm hợp đồng rõ hơn, nhưng cũng trở thành cam kết mà consumer có thể phụ thuộc. Thay đổi kiểu phải được quản lý:

- Thêm trường record có thể ảnh hưởng constructor call của consumer hoặc serialization.
- Đổi tên field có thể phá source và wire contract.
- Thêm enum value có thể khiến consumer cũ không xử lý được.
- Đổi kiểu long sang Money cần migration và adapter.
- Thay sealed hierarchy cần xem xét khả năng consumer exhaustively switch.
- Thay đổi nullability có thể làm lỗi runtime dù kiểu vẫn giống nhau.

Đối với thư viện Java, cần đánh giá source và binary compatibility. Với API/message, cần schema compatibility và cách xử lý consumer phiên bản cũ.

Có thể áp dụng lộ trình mở rộng rồi di chuyển:

1. Công bố kiểu mới có semantics rõ.
2. Cung cấp adapter từ hợp đồng cũ nếu chuyển đổi không làm mất thông tin.
3. Đánh dấu API cũ deprecated và nêu ví dụ migration.
4. Chuyển consumer và kiểm thử contract.
5. Loại bỏ kiểu cũ theo version và lịch đã công bố.

Không nên giữ một kiểu quá chung vĩnh viễn chỉ để tránh thay đổi. Cũng không nên đổi sang một kiểu mới mà không tính tới consumer hiện hữu.

## 16. Khi nào kiểu dữ liệu chung vẫn hợp lý?

Có những trường hợp kiểu chung phản ánh đúng bản chất của dữ liệu:

- Metadata tùy chọn do plugin mở rộng.
- Bản đồ thuộc tính được định nghĩa bởi người dùng.
- Bộ xử lý JSON tổng quát.
- Framework cần nhận object chưa biết kiểu cụ thể.
- Cache hoặc registry có key-value thật sự không đồng nhất.
- Công cụ phân tích dữ liệu cần làm việc với schema động.

Ngay cả khi dùng kiểu chung, cần làm rõ ranh giới:

- Quy định namespace và quy tắc tên khóa.
- Xác định kiểu giá trị được hỗ trợ.
- Có schema hoặc validator khi cấu trúc được biết trước.
- Xác định cách xử lý khóa lạ và giá trị không hợp lệ.
- Giới hạn kích thước và độ sâu của dữ liệu.
- Không trộn dữ liệu mở rộng với trường cốt lõi của miền.
- Có versioning nếu consumer phụ thuộc vào cấu trúc đó.

Kiểu chung là abstraction phù hợp khi cấu trúc thực sự mở. Nó trở thành hợp đồng ngầm khi một cấu trúc đã ổn định nhưng vẫn được biểu diễn như dữ liệu tùy ý.

## 17. Những sai lầm thường gặp

- **Dùng Map<String, Object> cho request đã biết schema:** caller phải tự nhớ khóa và kiểu.
- **Dùng Object làm kiểu trả về:** consumer phải kiểm tra class và ép kiểu.
- **Dùng String cho mọi ID:** dễ truyền nhầm định danh khác miền.
- **Dùng primitive không có đơn vị:** amount, duration và percentage có thể bị hiểu sai.
- **Dùng boolean cho nhiều kết quả:** từ chối, lỗi và chưa xác định bị gộp.
- **Dùng chuỗi trạng thái tùy ý:** lỗi chính tả và giá trị mới chỉ được phát hiện runtime.
- **Dùng List<Object> cho tập kết quả có cấu trúc:** consumer không biết phần tử hợp lệ.
- **Dùng mảng vị trí hoặc chuỗi phân cách:** thứ tự và delimiter trở thành quy ước ngầm.
- **Gộp missing, null và empty:** thao tác cập nhật có thể mang nghĩa sai.
- **Tạo generic quá tổng quát:** abstraction khó hiểu và không bảo vệ semantics.
- **Công bố kiểu nội bộ:** consumer phụ thuộc vào entity hoặc framework của provider.
- **Cho rằng record tự bảo đảm hợp đồng:** vẫn cần validation, semantics và schema evolution.
- **Tạo wrapper cho mọi primitive:** tăng ceremony mà không giảm rủi ro thực tế.
- **Đổi kiểu mà không có migration:** consumer cũ có thể lỗi compile, deserialize hoặc chạy sai.

## 18. Quy trình thay hợp đồng ngầm bằng kiểu có nghĩa

Khi gặp API dùng kiểu quá chung, hãy thực hiện:

1. **Tìm quy ước hiện tại:** liệt kê khóa, kiểu thực tế, đơn vị, trạng thái, nullability và cách ép kiểu.
2. **Xác định consumer:** xem mỗi bên thực sự đọc hoặc ghi những phần nào.
3. **Phân biệt cấu trúc mở và cấu trúc đã biết:** metadata mở có thể dùng map; request ổn định nên dùng kiểu có schema.
4. **Đặt tên theo miền:** tạo ID, amount, status, request/result có ngữ nghĩa.
5. **Chọn kiểu phù hợp:** record, value object, enum, sealed hierarchy hoặc generic có ràng buộc.
6. **Định nghĩa validation:** trường bắt buộc, miền giá trị, đơn vị và trường hợp unknown.
7. **Giữ kiểu nội bộ ở phía provider:** chuyển đổi qua adapter hoặc mapper tại biên.
8. **Thiết kế khả năng tiến hóa:** version, deprecation và xử lý consumer cũ.
9. **Kiểm thử hợp đồng:** compile-time, validation, serialization, unknown value và contract test.
10. **Chuyển consumer:** cung cấp ví dụ migration và loại bỏ quy ước cũ khi đã đủ điều kiện.

## 19. Checklist

- [ ] Chữ ký API thể hiện kiểu dữ liệu và ý nghĩa mà consumer cần.
- [ ] Object và Map<String, Object> chỉ được dùng khi cấu trúc thực sự mở.
- [ ] Các định danh khác miền không bị trộn vào một String.
- [ ] Số đo có đơn vị, currency hoặc semantics rõ.
- [ ] Trạng thái và kết quả có tập giá trị được công bố.
- [ ] Boolean chỉ dùng cho câu hỏi thực sự có hai trạng thái.
- [ ] Không dùng mảng vị trí hoặc chuỗi phân cách làm contract không có schema.
- [ ] Missing, null, empty và unknown được phân biệt khi nghiệp vụ cần.
- [ ] Generic có mục đích và giới hạn kiểu phù hợp.
- [ ] Kiểu nội bộ và framework không bị công bố qua ranh giới module.
- [ ] Có validation ở boundary và invariant ở domain.
- [ ] Có chính sách xử lý giá trị mới và schema evolution.
- [ ] Consumer được kiểm thử và có hướng dẫn chuyển đổi khi kiểu thay đổi.
- [ ] Không tạo wrapper hoặc abstraction chỉ vì hình thức mà không bảo vệ ngữ nghĩa.

Dùng kiểu dữ liệu quá chung khiến caller và consumer phải dựa vào quy ước ngầm về tên khóa, kiểu thực tế, đơn vị, trạng thái và nullability. Hợp đồng có tên và kiểu phù hợp giúp compiler, IDE, validation và test cùng bảo vệ ranh giới. Khi chọn record, value object, enum, sealed result hoặc generic có giới hạn theo đúng nhu cầu, các thành phần hiểu rõ điều chúng trao đổi và có thể thay đổi implementation với ít phụ thuộc ngoài ý muốn hơn.

