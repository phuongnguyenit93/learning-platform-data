# Đánh giá tổng số giả định giữa các bên thay vì chỉ đếm lời gọi

Khi đánh giá mức liên kết giữa hai thành phần, số lời gọi qua lại chỉ cho biết một phần của câu chuyện. Một service có thể gọi một API duy nhất nhưng phải biết cấu trúc bảng, thứ tự xử lý, cách retry, mã lỗi nội bộ và thời điểm dữ liệu được cập nhật của service kia. Ngược lại, hai thành phần có thể trao đổi nhiều lần qua một hợp đồng ổn định, dữ liệu rõ nghĩa và quy tắc lỗi được xác định; số lời gọi cao chưa chắc tạo ra mức phụ thuộc lớn.

Điều cần đánh giá là **các giả định mà bên gọi và bên cung cấp cùng phải duy trì để cộng tác đúng**. Giả định càng nhiều, càng ngầm định, càng dễ thay đổi và càng lan qua nhiều consumer thì chi phí phối hợp khi thay đổi càng cao. Một giao diện có ít method nhưng để lộ nhiều chi tiết triển khai có thể tạo coupling mạnh; một giao thức có nhiều message nhưng hợp đồng nhỏ, độc lập và tương thích có thể dễ bảo trì hơn.

Trong module thiết kế liên kết lỏng, việc đánh giá giả định giúp giữ hợp đồng cộng tác rõ ràng, giới hạn tác động dây chuyền và chọn cách giao tiếp phù hợp. Bài học tập trung vào cách lập danh sách giả định, xác định phạm vi và hậu quả của chúng, so sánh lời gọi đồng bộ với sự kiện bất đồng bộ, và kiểm tra hợp đồng bằng test.

## 1. Vì sao đếm lời gọi chưa đủ?

Giả sử `OrderService` gọi `PaymentService` một lần:

```java
paymentService.charge(order.getCustomer().getAccount().getId(),
                      order.getTotal().getAmount().longValue());
```

Chỉ có một lời gọi, nhưng bên gọi đang giả định rằng:

- `Order` luôn có `Customer` và `Account`.
- ID tài khoản là định danh mà payment service hiểu.
- `getTotal()` trả về đúng đơn vị tiền mà API mong đợi.
- `longValue()` không làm mất phần thập phân hoặc tràn giá trị.
- Payment service có thể xử lý charge ngay tại thời điểm gọi.
- Nếu method trả về bình thường thì giao dịch đã được ghi nhận.
- Nếu timeout, bên gọi biết charge chưa xảy ra hoặc có thể thử lại.
- Payment service không yêu cầu idempotency key hoặc một quy trình xác minh khác.

Một dòng code đã mang nhiều giả định về model, đơn vị, thời gian và lỗi. Nếu một trong số đó thay đổi, bên gọi có thể phải sửa dù chữ ký method vẫn giữ nguyên.

Ngược lại, một use case có thể gọi nhiều method trên một port nhỏ:

```java
PaymentAuthorization authorization = payments.authorize(command);
if (authorization.approved()) {
    orders.markPaymentAuthorized(command.orderId(), authorization.reference());
}
```

Nếu `PaymentCommand`, `PaymentAuthorization` và các trạng thái được định nghĩa theo hợp đồng ổn định, bên gọi không cần biết SDK, schema database hoặc các bước nội bộ của payment provider. Số lời gọi tăng nhưng số giả định về triển khai có thể thấp.

Do đó, số lời gọi là tín hiệu về tần suất tương tác. Nó không đo được độ sâu của hợp đồng, lượng kiến thức bị chia sẻ hoặc mức độ thay đổi ở bên này buộc bên kia phải thay đổi.

## 2. Giả định giữa hai bên là gì?

Giả định là điều một thành phần tin rằng thành phần cộng tác sẽ làm, hiểu hoặc duy trì, dù điều đó không được thể hiện đầy đủ trong hợp đồng công khai. Một số giả định là cần thiết và ổn định; vấn đề xuất hiện khi chúng không được ghi rõ, phụ thuộc chi tiết triển khai hoặc thay đổi mà không có cơ chế tương thích.

Ví dụ, khi gọi `customerRepository.findById(id)`, application có thể cần biết rằng:

- `id` có định dạng nào và có duy nhất trong phạm vi nào.
- Không tìm thấy trả `Optional.empty()` hay ném exception.
- Kết quả có phải dữ liệu mới nhất hay có thể đến từ cache.
- Method có thể block trong bao lâu.
- Caller có được phép sửa object trả về không.
- Repository có mở transaction hay tham gia transaction của caller.

Nếu các điều này ảnh hưởng tới cách caller hoạt động, chúng thuộc hợp đồng cộng tác và cần được làm rõ.

## 3. Các nhóm giả định cần kiểm tra

Không nên chỉ xem chữ ký method. Hãy kiểm tra các nhóm sau:

| Nhóm giả định | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Cấu trúc và kiểu dữ liệu | Hai bên có phụ thuộc vào class, field hoặc schema nội bộ không? | Consumer đọc trực tiếp `customer.account.status` |
| Ngữ nghĩa | Hai bên có hiểu giống nhau về tên, đơn vị và trạng thái không? | `amount` là VND hay USD; `approved` có nghĩa đã thu tiền chưa? |
| Thứ tự | Các lời gọi/message có phải đến đúng thứ tự không? | `Created` phải đến trước `Paid` |
| Thời gian | Bên kia phải phản hồi hoặc cập nhật trong bao lâu? | Caller giả định dữ liệu đã nhất quán ngay sau API call |
| Lỗi và retry | Timeout, từ chối và lỗi tạm thời được phân biệt thế nào? | Retry charge có thể tạo giao dịch thứ hai |
| Tính lặp | Gửi cùng yêu cầu nhiều lần cho kết quả ra sao? | Consumer không có idempotency key |
| Trạng thái và consistency | Ai sở hữu dữ liệu chuẩn, khi nào thay đổi có hiệu lực? | Hai service cùng ghi một bảng |
| Phiên bản và tương thích | Field, enum và schema có thể thay đổi ra sao? | Consumer lỗi khi gặp enum mới |
| Bảo mật và quyền truy cập | Danh tính, tenant và quyền được truyền thế nào? | Consumer tự suy ra tenant từ global context |
| Vòng đời và vận hành | Ai tạo, đóng, giám sát và xử lý backlog? | Producer dừng nhưng consumer vẫn giữ message chưa xử lý |

Một hợp đồng tốt không cần mô tả mọi chi tiết nội bộ. Nó cần mô tả đủ các giả định mà consumer thực sự phải dựa vào để hành xử đúng.

## 4. Đếm giả định theo phạm vi và tác động

Danh sách giả định giúp nhóm thảo luận cụ thể hơn, nhưng tổng số đơn thuần vẫn chưa phải thước đo tuyệt đối. Hai giả định có thể khác xa nhau về mức độ rủi ro. Ví dụ, một quy ước định dạng ngày có thể được cô lập trong adapter; một giả định rằng timeout đồng nghĩa với giao dịch thất bại có thể gây charge trùng và ảnh hưởng dữ liệu tài chính.

Với mỗi giả định, ghi lại tối thiểu:

1. **Nội dung:** bên gọi đang tin điều gì?
2. **Chủ sở hữu:** bên cung cấp hay bên gọi chịu trách nhiệm duy trì?
3. **Phạm vi:** một method, một consumer, nhiều service hay toàn hệ thống?
4. **Mức hiển thị:** có được ghi trong API/schema hay chỉ nằm trong implementation?
5. **Khả năng thay đổi:** giả định ổn định hay phụ thuộc công nghệ, vendor, tải hoặc môi trường?
6. **Hậu quả:** nếu sai, gây lỗi hiển thị, mất dữ liệu, giao dịch lặp hay vi phạm quyền truy cập?
7. **Cách bảo vệ:** contract test, schema validation, timeout policy, versioning hay monitoring?

Có thể dùng bảng sau trong review:

| Giả định | Phạm vi | Khả năng thay đổi | Hậu quả nếu sai | Cách bảo vệ |
|---|---|---|---|---|
| Amount dùng đơn vị minor currency | Payment port | Thấp nếu ghi rõ | Thu sai số tiền | Money type + contract test |
| Timeout không xác định kết quả charge | Một payment workflow | Có thể xảy ra thường xuyên | Charge lặp | Idempotency key + query status |
| Event được giao đúng một lần | Producer/consumer | Không thể bảo đảm chung | Mất hoặc xử lý lặp | At-least-once + idempotent consumer |
| Enum không bao giờ có giá trị mới | Tất cả consumer | Cao khi thêm trạng thái | Consumer crash hoặc bỏ qua dữ liệu | Unknown value handling |
| Consumer đọc bảng nội bộ của producer | Nhiều service | Cao khi schema đổi | Thay đổi dây chuyền | API/event contract riêng |

Nếu nhóm muốn dùng điểm số, có thể chấm từng giả định theo ba chiều: xác suất thay đổi, phạm vi lan truyền và mức độ hậu quả. Chẳng hạn, dùng thang thấp/vừa/cao để ưu tiên xử lý. Không nên cộng các điểm rồi tuyên bố một kiến trúc có “coupling 17 điểm” như một chỉ số khách quan; mục tiêu là làm lộ rủi ro và so sánh lựa chọn trong cùng bối cảnh.

## 5. Giả định ngầm thường nguy hiểm hơn số lần gọi

Giả định ngầm xuất hiện khi consumer phải suy luận hành vi từ implementation, tài liệu không đầy đủ hoặc kinh nghiệm của người viết.

Một ví dụ là consumer đọc bảng database do service khác sở hữu:

```sql
select id, status, paid_at
from payment_transaction
where order_id = ?;
```

Consumer có thể bắt đầu dựa vào tên bảng, ý nghĩa `status`, cách null được dùng, quy tắc cập nhật `paid_at`, index hoặc transaction isolation. Producer thay ORM, chuẩn hóa schema hoặc đổi cách lưu trạng thái có thể làm consumer hỏng mà không có API nào thay đổi.

Một ví dụ khác là consumer dựa vào thứ tự event tình cờ được quan sát trong môi trường hiện tại. Nếu producer chạy nhiều partition hoặc retry, thứ tự có thể khác. Nếu thứ tự là yêu cầu nghiệp vụ, nó phải được thiết kế và công bố rõ, ví dụ ordering theo aggregate ID với sequence number.

Giảm giả định ngầm bằng cách:

- Dùng port, DTO hoặc event schema mô tả nhu cầu cộng tác.
- Đặt tên theo ý nghĩa nghiệp vụ và nêu rõ đơn vị, trạng thái.
- Công bố semantics của lỗi, timeout, retry, ordering và idempotency.
- Giữ mapping giữa model nội bộ và hợp đồng ở adapter.
- Kiểm thử các điều consumer được phép dựa vào.

## 6. Một lời gọi đồng bộ có thể mang nhiều giả định

API đồng bộ thường thuận tiện khi caller cần câu trả lời ngay để tiếp tục quyết định. Tuy nhiên, một lời gọi qua mạng có nhiều thuộc tính cần được thống nhất.

Ví dụ hợp đồng payment:

```java
public record PaymentCommand(
    String orderId,
    long amountMinorUnits,
    String currency,
    String idempotencyKey
) {}

public enum AuthorizationStatus {
    APPROVED,
    DECLINED,
    PENDING
}

public record PaymentAuthorization(
    AuthorizationStatus status,
    String providerReference,
    String reason
) {
    public boolean approved() {
        return status == AuthorizationStatus.APPROVED;
    }

    public static PaymentAuthorization approved(String reference) {
        return new PaymentAuthorization(AuthorizationStatus.APPROVED, reference, null);
    }

    public static PaymentAuthorization declined(String reason) {
        return new PaymentAuthorization(AuthorizationStatus.DECLINED, null, reason);
    }

    public static PaymentAuthorization pending(String reference) {
        return new PaymentAuthorization(AuthorizationStatus.PENDING, reference, null);
    }
}

public interface PaymentPort {
    PaymentAuthorization authorize(PaymentCommand command);
}
```

Hợp đồng này giúp thể hiện đơn vị tiền, currency, idempotency key và trạng thái `PENDING`. Tuy vậy, nó vẫn cần quy định thêm:

- `authorize` có thể block bao lâu và timeout được biểu diễn thế nào.
- `DECLINED` là kết quả nghiệp vụ hay lỗi kỹ thuật.
- Khi timeout, caller phải truy vấn trạng thái bằng key/reference nào.
- Gửi lại cùng idempotency key có trả về kết quả cũ không.
- `providerReference` có thể rỗng trong trạng thái nào.
- Consumer phải xử lý giá trị enum chưa biết như thế nào.

Một interface nhỏ không tự động tạo hợp đồng ít giả định. Chất lượng phụ thuộc vào semantics và các cam kết được mô tả, kiểm tra.

## 7. Nhiều lời gọi qua abstraction ổn định có thể ít coupling hơn

Một application service có thể dùng nhiều thao tác repository:

```java
Optional<Order> findById(OrderId id);
void save(Order order);
void markSubmitted(OrderId id, SubmissionReference reference);
```

Nếu đây là các thao tác theo ngôn ngữ nghiệp vụ, không làm lộ SQL, ORM session, table hoặc transaction nội bộ, consumer chỉ phụ thuộc hợp đồng của repository. Ba lời gọi không nhất thiết tạo ba nhóm phụ thuộc triển khai.

Ngược lại, một method như `executeSql(String sql)` chỉ có một lời gọi nhưng buộc caller biết schema, dialect, transaction và cách ánh xạ dữ liệu. API ít method nhưng bề mặt giả định rất rộng.

Khi review, hãy xem consumer phải biết gì để gọi đúng, hiểu đúng kết quả và xử lý lỗi. Đó là lượng kiến thức được chia sẻ giữa hai bên.

## 8. Sự kiện bất đồng bộ không tự động giảm giả định

Event giúp producer công bố một sự kiện đã xảy ra mà không cần gọi trực tiếp từng consumer. Nó có thể giảm coupling thời gian và cho phép nhiều consumer độc lập. Nhưng event-driven communication tạo ra các giả định khác:

- Message có thể được giao nhiều lần.
- Consumer có thể xử lý chậm hoặc ngừng hoạt động.
- Event có thể đến trễ hoặc sai thứ tự nếu không có bảo đảm ordering.
- Schema cần tương thích khi producer và consumer triển khai ở thời điểm khác nhau.
- Producer không biết mọi consumer đã xử lý xong hay chưa.
- Cần quản lý retry, dead-letter, replay và quan sát backlog.
- Consumer cần xử lý idempotently để chống duplicate.

Ví dụ event:

```java
import java.time.Instant;

public record OrderPaid(
    String eventId,
    int schemaVersion,
    String orderId,
    long amountMinorUnits,
    String currency,
    long aggregateSequence,
    Instant occurredAt
) {}
```

Event nên mô tả sự kiện đã xảy ra (`OrderPaid`), không phải yêu cầu consumer phải thực hiện một hành động (`SendInvoiceNow`). Nó thường cần event ID để deduplicate, schema version để diễn giải payload, sequence nếu cần kiểm tra thứ tự trong aggregate và timestamp với semantics rõ ràng.

Event cũng không nên là bản sao toàn bộ entity nội bộ. Chỉ công bố dữ liệu mà consumer được phép dựa vào. Nếu consumer cần thêm dữ liệu, cân nhắc một query/API riêng hoặc một event bổ sung với hợp đồng rõ ràng.

## 9. So sánh giả định của giao tiếp đồng bộ và bất đồng bộ

| Khía cạnh | Gọi đồng bộ | Event bất đồng bộ |
|---|---|---|
| Thời gian | Caller chờ phản hồi hoặc timeout | Producer có thể tiếp tục sau khi publish được chấp nhận |
| Kết quả | Có thể trả kết quả trực tiếp | Consumer xử lý sau; producer thường không biết kết quả từng consumer |
| Lỗi | Cần phân biệt lỗi nghiệp vụ, lỗi kỹ thuật và timeout | Cần retry, dead-letter, replay và xử lý duplicate |
| Thứ tự | Thứ tự gọi trong một luồng dễ quan sát hơn | Ordering phụ thuộc broker, partition và key |
| Tương thích | API version và deploy compatibility | Schema version và consumer/provider rollout |
| Consistency | Caller có thể cần read-after-write | Thường có eventual consistency |
| Coupling thời gian | Caller và provider cần cùng khả dụng cho request | Producer và consumer có thể hoạt động lệch thời điểm |
| Vận hành | Theo dõi latency, timeout và error rate | Theo dõi backlog, age, retry và dead-letter |

Chọn cách giao tiếp theo nhu cầu của use case. Nếu người dùng cần biết ngay payment bị từ chối, một API đồng bộ có thể phù hợp. Nếu nhiều thành phần cần phản ứng sau khi đơn đã được xác nhận, event có thể phù hợp hơn. Không chuyển sang event chỉ vì muốn giảm số lời gọi; hãy đánh giá tổng giả định mới về delivery, ordering, consistency và vận hành.

## 10. Giả định về thứ tự và tính lặp

Một luồng có thể gửi `OrderCreated`, `PaymentAuthorized` và `OrderFulfilled`. Nếu consumer nhận `OrderFulfilled` trước `PaymentAuthorized`, nó có thể đưa đơn sang trạng thái sai. Nếu broker giao lại `PaymentAuthorized`, consumer có thể ghi nhận cùng thanh toán hai lần.

Nếu thứ tự theo aggregate là bắt buộc:

- Gắn aggregate ID và sequence number vào event.
- Chọn partition key theo aggregate nếu broker hỗ trợ ordering theo partition.
- Consumer kiểm tra sequence, phát hiện gap hoặc event cũ.
- Xác định cách xử lý khi event đến sai thứ tự: buffer, retry hoặc yêu cầu replay.

Nếu delivery có thể lặp, consumer nên xử lý idempotently. Một cách thường dùng là lưu `eventId` đã xử lý cùng thay đổi nghiệp vụ trong cùng transaction:

```sql
begin;

with newly_processed as (
    insert into processed_event(event_id)
    values (?)
    on conflict do nothing
    returning event_id
)
update invoice
set payment_status = 'PAID'
where order_id = ?
  and exists (select 1 from newly_processed);

commit;
```

Đoạn SQL dùng cú pháp PostgreSQL và giả định `processed_event.event_id` có unique constraint. CTE chỉ cho phép cập nhật invoice khi event ID mới được ghi nhận. Điều quan trọng là việc ghi nhận idempotency và cập nhật nghiệp vụ phải được bảo vệ bởi cùng transaction hoặc cơ chế consistency tương đương.

Không giả định “exactly once” chỉ vì broker cung cấp một tính năng có tên tương tự. Cần xác định chính xác phạm vi bảo đảm: broker, consumer offset, transaction, external side effect hay toàn bộ workflow. Với API payment, idempotency key cũng cần được giữ ổn định qua retry và có thời hạn lưu đủ dài theo hợp đồng provider.

## 11. Giả định về lỗi và timeout

Timeout không đồng nghĩa với thao tác thất bại. Caller có thể mất kết nối sau khi provider đã thực hiện hành động nhưng trước khi phản hồi đến nơi.

Ví dụ, khi `authorize()` timeout, có ít nhất ba khả năng:

1. Request chưa đến provider.
2. Provider nhận nhưng chưa xử lý xong.
3. Provider đã authorize thành công nhưng phản hồi bị mất.

Nếu caller tự động gửi một request mới với idempotency key khác, có thể tạo authorization thứ hai. Hợp đồng nên định nghĩa cách retry và truy vấn trạng thái.

Phân loại lỗi hữu ích:

| Loại kết quả | Ý nghĩa | Cách xử lý thường gặp |
|---|---|---|
| Business rejection | Quy tắc nghiệp vụ từ chối | Không retry tự động; hiển thị hoặc chuyển luồng phù hợp |
| Validation error | Request vi phạm hợp đồng | Sửa request; không retry nguyên trạng |
| Transient failure | Lỗi tạm thời có thể phục hồi | Retry có backoff, jitter và giới hạn |
| Timeout / unknown outcome | Chưa biết thao tác đã hoàn tất chưa | Dùng idempotency key hoặc query trạng thái trước khi thử lại |
| Permanent integration failure | Credential, endpoint hoặc cấu hình sai | Cảnh báo và xử lý cấu hình; không retry vô hạn |

Nếu consumer phải phân tích exception nội bộ của provider để quyết định retry, hợp đồng đang làm lộ implementation. Adapter nên chuyển lỗi kỹ thuật sang các loại lỗi mà application có thể hiểu và xử lý ổn định.

## 12. Giả định về dữ liệu, đơn vị và trạng thái

Các từ giống nhau có thể mang nghĩa khác nhau giữa hai hệ thống. Ví dụ `createdAt` có thể là thời điểm tạo record, thời điểm nghiệp vụ xảy ra hoặc thời điểm producer phát event. `amount` có thể là đơn vị tiền nhỏ nhất hay số thập phân. `status=SUCCESS` có thể là payment đã authorize, capture hay settlement.

Để giảm hiểu nhầm:

- Đặt tên rõ nghĩa như `amountMinorUnits`, `occurredAt`, `capturedAt`.
- Nêu đơn vị, currency, timezone và precision.
- Phân biệt trạng thái nghiệp vụ với trạng thái kỹ thuật.
- Nêu field bắt buộc, optional, nullable và giá trị mặc định.
- Xác định ai là source of truth cho từng dữ liệu.
- Không yêu cầu consumer tự đọc database nội bộ để hoàn thiện ý nghĩa event.

Một hợp đồng nên nói rõ `OrderPaid` nghĩa là payment đã capture thành công hay chỉ mới authorize. Sự khác biệt ảnh hưởng trực tiếp tới fulfillment và kế toán.

## 13. Giả định về phiên bản và tiến hóa schema

Producer và consumer có thể được triển khai không đồng thời. Một schema mới phải tương thích với consumer cũ trong khoảng thời gian rollout, hoặc cần một chiến lược versioning rõ ràng.

Các thay đổi cần xem xét:

| Thay đổi | Rủi ro tương thích |
|---|---|
| Thêm field optional có default rõ | Thường dễ tương thích nếu consumer bỏ qua field lạ |
| Thêm field required | Consumer cũ có thể không cung cấp hoặc không hiểu |
| Đổi tên field | Consumer cũ không tìm thấy dữ liệu |
| Đổi đơn vị hoặc semantics | Payload vẫn parse nhưng hành vi sai |
| Thêm enum value | Consumer dùng exhaustive switch có thể lỗi |
| Xóa field | Consumer cũ có thể vẫn cần field đó |
| Thay kiểu dữ liệu | Parser hoặc phép chuyển đổi có thể thất bại |

Thêm field không tự động là backward-compatible nếu consumer strict schema hoặc deserialize vào type không chấp nhận unknown field. Ngược lại, một thay đổi không làm schema khác đi vẫn có thể phá hợp đồng nếu semantics thay đổi.

Chiến lược phổ biến là ưu tiên thay đổi additive, consumer bỏ qua field chưa biết khi an toàn, producer duy trì field cũ trong giai đoạn migration và chỉ xóa sau khi xác minh consumer đã chuyển. Với thay đổi không tương thích, dùng version mới hoặc quy trình migrate có thời gian hỗ trợ rõ ràng.

## 14. Hợp đồng công khai phải nhỏ và theo ngôn ngữ nghiệp vụ

Một API tốt chỉ công bố những gì consumer cần để hoàn thành trách nhiệm của mình. Ví dụ, `PaymentPort` nên nhận `PaymentCommand` và trả `PaymentAuthorization`; nó không nên trả `VendorPaymentResponse`, `HttpStatusCode`, `JdbcEntity` hoặc một object SDK có nhiều field nội bộ.

Tương tự, event `OrderPaid` nên mang các dữ liệu cần thiết để consumer phản ứng với việc đơn đã được thanh toán. Tránh gửi toàn bộ object graph `Order` gồm quan hệ ORM, proxy và field không thuộc hợp đồng.

Hợp đồng cần xác định:

- Tên và ý nghĩa của operation/event.
- Kiểu dữ liệu, đơn vị, format và constraints.
- Kết quả thành công và các loại lỗi.
- Timeout, retry, idempotency và ordering nếu có liên quan.
- Ownership và source of truth.
- Quy tắc tương thích, versioning và deprecation.
- Security context, tenant scope và quyền truy cập.

Không nên mô tả implementation như index database, tên class vendor hoặc thứ tự gọi method nội bộ trừ khi chúng thật sự là một phần hợp đồng được hỗ trợ.

## 15. Dùng adapter để tập trung giả định với bên ngoài

Adapter là nơi chuyển đổi giữa hợp đồng nội bộ và giao thức bên ngoài. Nó giúp giới hạn hiểu biết về vendor, schema hoặc transport ở một vùng cụ thể.

```java
// PaymentAuthorization và các exception dưới đây thuộc hợp đồng application.
final class PaymentProviderProtocolException extends RuntimeException {
    PaymentProviderProtocolException(String message) {
        super(message);
    }
}

final class PaymentOutcomeUnknown extends RuntimeException {
    PaymentOutcomeUnknown(String idempotencyKey, Throwable cause) {
        super("Payment outcome is unknown for key " + idempotencyKey, cause);
    }
}

public interface PaymentPort {
    PaymentAuthorization authorize(PaymentCommand command);
}

public final class VendorPaymentAdapter implements PaymentPort {
    private final VendorClient client;

    public VendorPaymentAdapter(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentAuthorization authorize(PaymentCommand command) {
        VendorRequest request = new VendorRequest(
            command.orderId(),
            command.amountMinorUnits(),
            command.currency(),
            command.idempotencyKey()
        );

        try {
            VendorResponse response = client.authorize(request);
            return switch (response.status()) {
                case "APPROVED" -> PaymentAuthorization.approved(response.reference());
                case "DECLINED" -> PaymentAuthorization.declined(response.reason());
                case "PENDING" -> PaymentAuthorization.pending(response.reference());
                default -> throw new PaymentProviderProtocolException(
                    "Unknown payment status"
                );
            };
        } catch (VendorTimeoutException ex) {
            throw new PaymentOutcomeUnknown(command.idempotencyKey(), ex);
        }
    }
}
```

Các type `VendorClient`, `VendorRequest` và `VendorResponse` thuộc SDK bên ngoài. Chúng không xuất hiện trong port hoặc use case. Adapter tập trung việc mapping trạng thái và timeout; application xử lý các kết quả đã được đặt tên theo nghiệp vụ.

Adapter không thể tự loại bỏ mọi giả định. Nó cần có test cho mapping, semantics và phiên bản SDK; cần biết hợp đồng provider về idempotency và timeout. Lợi ích là những giả định đó được tập trung và kiểm soát tại một ranh giới thay vì rải trong nhiều consumer.

## 16. Đánh giá số lượng giả định trong một thay đổi thực tế

Giả sử payment provider đổi field `amount` từ đơn vị tiền nhỏ nhất sang chuỗi decimal. Hãy so sánh hai thiết kế.

**Thiết kế A — SDK bị lộ:** năm service import `VendorRequest`, tự tạo request, tự đổi amount và tự bắt exception vendor. Thay đổi có thể yêu cầu sửa năm consumer, năm bộ test và nhiều quy tắc mapping. Số lời gọi có thể chỉ là một lần mỗi service, nhưng giả định về SDK đã lan rộng.

**Thiết kế B — adapter:** năm use case gọi cùng `PaymentPort` bằng `Money` hoặc `amountMinorUnits`. Chỉ `VendorPaymentAdapter` đổi cách serialize request; contract test xác nhận mapping và các use case test không cần biết field vendor. Số lời gọi có thể tương đương, nhưng giả định về provider tập trung ở một nơi.

Trong review, hãy hỏi:

- Khi thay field/schema bên cung cấp, bao nhiêu consumer phải biết?
- Khi semantics thay đổi, bao nhiêu quyết định nghiệp vụ bị ảnh hưởng?
- Có thể kiểm tra giả định ở một adapter/test hay phải kiểm tra ở mọi caller?
- Consumer có phải đồng bộ release với provider không?
- Có thể triển khai hai phiên bản cùng tồn tại trong thời gian migration không?

Phạm vi sửa đổi thực tế là một chỉ báo tốt về coupling. Tuy nhiên, cần phân biệt số file thay đổi do code duplication với số consumer thực sự bị ràng buộc bởi hợp đồng. Mục tiêu là giảm kiến thức triển khai lan truyền, không phải ép mọi thay đổi chỉ chạm một file bằng cách tạo abstraction quá tổng quát.

## 17. Kiểm thử hợp đồng để biến giả định thành cam kết

Một giả định quan trọng nên được thể hiện trong test hoặc validation tự động.

### 17.1. Unit test cho semantics của port

Application test có thể dùng fake `PaymentPort` để xác nhận use case xử lý `APPROVED`, `DECLINED`, `PENDING` và unknown outcome đúng cách. Test này không kiểm tra SDK vendor; nó kiểm tra chính sách của application.

### 17.2. Adapter test cho mapping và lỗi

Adapter test xác nhận:

- Amount và currency được chuyển đúng đơn vị.
- Idempotency key được giữ nguyên qua retry.
- Response vendor được ánh xạ thành trạng thái nghiệp vụ đúng.
- Timeout trở thành `PaymentOutcomeUnknown`, không bị coi là decline.
- Giá trị response không biết được xử lý an toàn.

### 17.3. Consumer-driven contract test

Khi nhiều consumer dùng chung API, consumer-driven contract test có thể ghi nhận phần hợp đồng mà consumer thực sự sử dụng. Provider chạy xác minh để bảo đảm vẫn đáp ứng những kỳ vọng đó trước khi phát hành.

Contract test không thay thế integration test với provider thật trong mọi trường hợp. Nó kiểm tra giao kèo ở ranh giới; integration test còn xác minh kết nối, authentication, serialization và hành vi môi trường.

### 17.4. Event schema và consumer test

Với event, kiểm tra schema compatibility trong pipeline và test consumer với:

- Field optional bị thiếu.
- Field mới mà consumer chưa biết.
- Enum value mới.
- Message duplicate.
- Message đến sai thứ tự hoặc có sequence gap.
- Payload không hợp lệ hoặc version không được hỗ trợ.

Test nên phản ánh các giả định có ảnh hưởng tới correctness, không chỉ kiểm tra JSON có parse được.

## 18. Quan sát runtime để kiểm chứng giả định vận hành

Một hợp đồng có thể ghi rõ retry và timeout nhưng hệ thống vẫn vận hành sai nếu cấu hình thực tế không khớp. Cần quan sát:

- Latency và timeout rate của API.
- Tỷ lệ business rejection so với lỗi kỹ thuật.
- Số lần retry và số request trùng idempotency key.
- Event backlog, message age, retry count và dead-letter count.
- Tỷ lệ schema validation failure.
- Consumer lag và thời gian hoàn tất xử lý.
- Số lần fallback hoặc query trạng thái sau timeout.

Metrics và logs nên dùng correlation ID, request ID hoặc event ID để nối các bước liên quan. Tránh ghi secret, payment data nhạy cảm hoặc thông tin cá nhân không cần thiết.

Nếu giả định về thời gian xử lý là 200 ms nhưng p99 thường xuyên vượt quá 2 giây, contract/timeout policy hoặc kiến trúc gọi cần được xem xét. Nếu consumer liên tục nhận event duplicate, idempotency chưa được thực hiện đúng hoặc broker đang hoạt động theo semantics mà consumer chưa tính đến.

## 19. Khi nào không cần tạo abstraction mới?

Đếm giả định không phải lý do để tạo interface cho mọi class. Nếu hai class nằm trong cùng một module, có cùng owner, thay đổi cùng nhịp và không có ranh giới triển khai riêng, một abstraction mới có thể chỉ làm code dài hơn.

Tạo port/adapter hoặc contract riêng khi:

- Consumer cần tách khỏi vendor, framework hoặc hạ tầng có thể thay đổi.
- Nhiều consumer cần cùng một semantics ổn định.
- Có ranh giới deploy, process, team hoặc quyền sở hữu dữ liệu.
- Cần kiểm thử độc lập hoặc thay implementation theo môi trường.
- Một thay đổi triển khai đang lan sang nhiều caller.

Không cần tách chỉ vì method có nhiều lần gọi hoặc tên class dài. Hãy chọn abstraction theo nhu cầu và ngôn ngữ của consumer, đồng thời tránh một interface chung chung như `execute(Object)` khiến mọi semantics trở lại thành giả định ngầm.

## 20. Quy trình đánh giá tổng số giả định

Khi review một quan hệ cộng tác, có thể làm theo các bước:

1. **Xác định hai bên.** Ai là consumer, ai sở hữu hợp đồng và ai sở hữu dữ liệu?
2. **Liệt kê tương tác.** Ghi các method call, request, event, shared table và shared state.
3. **Lập danh sách giả định.** Xem cấu trúc, semantics, thứ tự, thời gian, lỗi, idempotency, consistency, version, security và lifecycle.
4. **Tách giả định công khai và ngầm định.** Điều gì được ghi trong schema/API; điều gì consumer phải suy luận?
5. **Đánh giá phạm vi và tác động.** Nếu giả định thay đổi, bao nhiêu consumer, workflow hoặc lần phát hành bị ảnh hưởng?
6. **Xác định owner.** Bên nào phải giữ cam kết và nơi nào chịu trách nhiệm mapping?
7. **Chọn cách giao tiếp.** Đồng bộ khi cần kết quả ngay; event khi cần tách thời điểm và phản ứng độc lập.
8. **Bổ sung bảo vệ.** Contract test, schema validation, idempotency, versioning, timeout và observability.
9. **Kiểm tra rollout.** Provider và consumer có thể triển khai lệch phiên bản trong bao lâu?
10. **Đánh giá lại sau thay đổi.** Số consumer phải sửa và lượng kiến thức triển khai bị lộ có giảm không?

## 21. Checklist tự đánh giá

- Review có đang chỉ đếm số lần gọi hoặc số method không?
- Mỗi consumer phải biết những chi tiết cấu trúc và semantics nào?
- Đơn vị, timezone, precision và ý nghĩa trạng thái đã rõ chưa?
- Timeout, retry, lỗi tạm thời và unknown outcome đã được phân biệt chưa?
- Request có idempotency key khi retry có thể lặp side effect không?
- Event có quy tắc delivery, duplicate, ordering và replay rõ ràng không?
- Ai sở hữu source of truth và consistency model?
- Consumer có phụ thuộc bảng, entity hoặc SDK nội bộ của bên kia không?
- Schema/API có chiến lược versioning và deprecation không?
- Các giả định quan trọng có contract test hoặc validation tự động không?
- Adapter có tập trung mapping và lỗi của bên ngoài không?
- Có metrics để phát hiện giả định vận hành đang sai không?
- Nếu một giả định thay đổi, phạm vi consumer và release bị ảnh hưởng là bao nhiêu?
- Abstraction được tạo ra có phản ánh nhu cầu thật của consumer không?

## Kết luận

Mức liên kết giữa các bên phụ thuộc vào lượng kiến thức và giả định họ phải chia sẻ, không chỉ số lần gọi. Một lời gọi có thể mang theo nhiều giả định về dữ liệu, thứ tự, thời gian, lỗi, trạng thái và phiên bản; nhiều lời gọi qua hợp đồng nhỏ, ổn định vẫn có thể duy trì liên kết lỏng. Hãy lập danh sách giả định, xác định owner, phạm vi và hậu quả khi chúng sai, sau đó làm rõ các cam kết trong port, API hoặc event schema. Contract test, adapter, versioning và quan sát runtime biến những điều ngầm định thành điều có thể kiểm tra. Khi đánh giá một thay đổi, hãy xem bao nhiêu consumer phải biết chi tiết triển khai mới và bao nhiêu giả định có thể được giữ lại ở ranh giới sở hữu chúng.
