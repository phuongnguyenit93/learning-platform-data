# Làm rõ hành vi lặp lại an toàn và tác dụng phụ cần xảy ra đúng phạm vi

Trong một hệ thống có mạng, cơ sở dữ liệu hoặc message broker, cùng một yêu cầu có thể được gửi nhiều lần. Client có thể timeout dù server đã xử lý xong; broker có thể giao lại message khi consumer chưa xác nhận; người dùng có thể nhấn nút hai lần; một tiến trình có thể khởi động lại sau khi đã thực hiện một phần công việc. Nếu mỗi lần nhận yêu cầu đều tạo thêm một đơn hàng, một khoản thu hoặc một email, hệ thống sẽ phát sinh tác dụng phụ ngoài ý muốn.

Để xử lý tình huống này, cần làm rõ hai điều: **lặp lại cùng một ý định phải tạo ra kết quả nghiệp vụ ổn định**, và **mỗi tác dụng phụ chỉ được thực hiện trong phạm vi mà hợp đồng cho phép**. Tính lặp lại an toàn thường được gọi là *idempotency*. Nó không đơn giản là bỏ qua mọi yêu cầu trùng nhau. Hệ thống phải nhận diện đúng một ý định, phân biệt yêu cầu lặp với yêu cầu mới, lưu kết quả đủ để trả lời lần gọi lại và kiểm soát những tác động bên ngoài có thể xảy ra nhiều lần.

Trong Test-Driven Development (TDD), các quy tắc này cần được mô tả bằng test trước khi triển khai. Test phải kiểm tra cả kết quả trả về lẫn trạng thái và tác dụng phụ: cùng một khóa yêu cầu không tạo hai đơn hoặc hai giao dịch; khóa khác nhau vẫn đại diện cho hai ý định độc lập; cùng khóa nhưng nội dung khác phải được xử lý rõ ràng; và lỗi giữa chừng không để lại trạng thái nửa vời.

## 1. Hiểu đúng tính lặp lại an toàn

Một thao tác được gọi là idempotent khi thực hiện một lần hay nhiều lần với cùng ý định và cùng điều kiện đầu vào sẽ có cùng hiệu quả nghiệp vụ như thực hiện một lần. Với phép biến đổi trạng thái, có thể hình dung:

\[
f(f(x)) = f(x)
\]

Ví dụ, đặt trạng thái tài khoản thành `LOCKED` là thao tác có thể lặp an toàn: đặt `LOCKED` lần nữa không tạo thêm một lần khóa mới. Ngược lại, thao tác “tăng số lượng lên 1” không idempotent: gọi hai lần làm số lượng tăng hai đơn vị.

| Thao tác | Có thể lặp an toàn? | Lý do |
|---|---|---|
| `setStatus(LOCKED)` | Thường có | Trạng thái cuối vẫn là `LOCKED`. |
| `replaceAddress(address)` với cùng địa chỉ | Thường có | Giá trị được đặt về cùng một nội dung. |
| `incrementBalance(10000)` | Không | Mỗi lần gọi cộng thêm tiền. |
| `createOrder(request)` | Không tự nhiên | Mỗi lần gọi có thể tạo một đơn mới. |
| `chargeCard(100000)` | Không tự nhiên | Mỗi lần gọi có thể tạo một khoản thu mới. |
| `sendEmail(message)` | Không tự nhiên | Mỗi lần gọi có thể gửi thêm một email. |
| `PUT /profiles/42` đặt toàn bộ profile | Thường có | Cùng nội dung đưa tài nguyên về cùng trạng thái, nếu không có tác động phụ phụ thêm. |
| `DELETE /profiles/42` | Thường có về trạng thái tài nguyên | Sau lần đầu tài nguyên đã vắng mặt; response từng lần có thể khác nhau. |

Tính idempotent nói về hiệu quả nghiệp vụ, không nhất thiết yêu cầu response HTTP giống từng byte ở mọi lần gọi. Ví dụ lần đầu xóa tài nguyên có thể trả `204`, lần sau trả `404`; trạng thái cuối vẫn giống nhau. Tuy nhiên, với API tạo đơn dùng idempotency key, caller thường cần nhận lại cùng mã đơn và kết quả của lần xử lý đầu tiên để biết yêu cầu đã được thực hiện.

## 2. Vì sao cùng một yêu cầu có thể xuất hiện nhiều lần?

Gửi lại yêu cầu là một cơ chế phục hồi phổ biến. Nó không luôn có nghĩa người dùng chủ động thực hiện lại thao tác.

- **Timeout không rõ kết quả:** server đã tạo đơn và ghi dữ liệu, nhưng response bị mất trên đường về. Client không biết thao tác đã hoàn tất hay chưa nên gửi lại.
- **Mất kết nối sau khi gửi:** client không nhận được xác nhận, dù server có thể đã xử lý request.
- **Retry tự động:** HTTP client, SDK, service mesh hoặc job scheduler gửi lại khi gặp lỗi tạm thời.
- **Giao message ít nhất một lần:** broker giao lại message khi consumer chưa ACK hoặc ACK bị mất.
- **Người dùng thao tác lặp:** nút gửi bị nhấn hai lần hoặc trang được tải lại sau khi trình duyệt không nhận response.
- **Khôi phục tiến trình:** worker khởi động lại và đọc lại công việc chưa được đánh dấu hoàn tất.

Điểm khó là server có thể đã thực hiện tác dụng phụ trước khi client biết kết quả. Không thể suy ra “không nhận được response” đồng nghĩa “server chưa làm gì”. Vì vậy, retry các thao tác tạo trạng thái hoặc gọi dịch vụ ngoài cần một cơ chế nhận diện ý định lặp.

## 3. Idempotency key nhận diện một ý định nghiệp vụ

Một cách phổ biến là client gửi một **idempotency key** cùng request. Khóa này đại diện cho một lần người dùng hoặc hệ thống quyết định thực hiện một hành động. Nếu cùng ý định được gửi lại, client phải dùng lại khóa cũ. Nếu người dùng tạo một hành động mới, client tạo khóa mới.

Ví dụ request tạo đơn:

```http
POST /api/orders
Idempotency-Key: checkout-2026-04-001
Content-Type: application/json

{
  "cartId": "cart-17",
  "paymentMethodId": "card-42"
}
```

Server có thể lưu khóa cùng phạm vi, dấu vân tay request, trạng thái xử lý và response đã tạo. Khi nhận lại cùng khóa:

1. Nếu request trước đã hoàn tất và nội dung tương đương, trả lại kết quả đã lưu.
2. Nếu request trước đang xử lý, áp dụng chính sách đã công bố: chờ, trả trạng thái đang xử lý hoặc cho caller truy vấn trạng thái.
3. Nếu cùng khóa nhưng payload khác, từ chối vì một khóa không được đại diện cho hai ý định khác nhau.
4. Nếu khóa chưa từng được dùng, bắt đầu xử lý và ghi nhận kết quả theo cách an toàn với cạnh tranh.

Không tự tạo khóa mới ở server cho mỗi lần retry của client. Nếu mỗi lần gửi lại có một khóa mới, hệ thống không thể nhận ra chúng là cùng một ý định.

## 4. Phạm vi của khóa phải được xác định rõ

Một khóa đơn lẻ có thể vô tình trùng giữa hai khách hàng hoặc hai loại thao tác. Vì vậy, khóa thường cần được kết hợp với một phạm vi (scope), chẳng hạn:

- Tenant hoặc tài khoản gọi API.
- Người dùng hoặc khách hàng sở hữu thao tác.
- Loại hành động, ví dụ `CREATE_ORDER` hoặc `CAPTURE_PAYMENT`.
- Tài nguyên liên quan, nếu hợp đồng quy định khóa chỉ duy nhất trong một tài nguyên.
- Idempotency key do caller tạo.

Có thể hình dung khóa duy nhất là bộ `(tenant_id, operation_type, idempotency_key)`. Một hệ thống khác có thể dùng `(customer_id, endpoint, key)`. Chọn phạm vi sao cho cùng một khóa không vô tình chặn một hành động hợp lệ của caller khác, nhưng cũng không cho phép caller dùng lại khóa để tạo tác dụng phụ thứ hai.

Ví dụ: khách hàng A và khách hàng B cùng gửi chuỗi `request-1`. Nếu hệ thống chỉ lưu chuỗi khóa, yêu cầu của B có thể bị hiểu nhầm là bản lặp của A. Kết hợp tenant hoặc customer scope giúp tách hai ý định độc lập.

Phạm vi cũng cần gắn với quyền truy cập. Khi trả lại response đã lưu, server phải xác minh caller hiện tại được phép xem kết quả thuộc khóa đó. Không để idempotency key trở thành cách truy cập dữ liệu của người khác.

## 5. Cùng khóa nhưng payload khác phải có quy tắc

Một khóa nên gắn với nội dung request đầu tiên. Nếu cùng khóa được dùng lại với payload khác, server không nên âm thầm trả kết quả cũ hoặc thực hiện tác dụng phụ mới.

Ví dụ:

| Lần gọi | Idempotency key | Payload | Hành vi mong đợi |
|---|---|---|---|
| 1 | `checkout-001` | Giỏ `cart-17`, phương thức `card-42` | Xử lý và lưu kết quả. |
| 2 | `checkout-001` | Giỏ `cart-17`, phương thức `card-42` | Trả lại kết quả đã lưu. |
| 3 | `checkout-001` | Giỏ `cart-18`, phương thức `card-42` | Từ chối do khóa đã gắn với payload khác. |
| 4 | `checkout-002` | Giỏ `cart-18`, phương thức `card-42` | Xem như ý định mới và xử lý theo quy tắc nghiệp vụ. |

Để so sánh request, có thể tạo fingerprint từ các trường có ý nghĩa nghiệp vụ sau khi chuẩn hóa. Không nên hash trực tiếp JSON thô nếu thứ tự field, khoảng trắng hoặc định dạng số có thể thay đổi nhưng ý nghĩa không đổi. Ngược lại, không bỏ qua trường quan trọng như số tiền, tiền tệ, tài khoản nhận hoặc sản phẩm.

Fingerprint cần được tạo từ dữ liệu đã xác thực và chuẩn hóa. Với thông tin nhạy cảm, tránh lưu payload thô hoặc hash yếu có thể làm lộ dữ liệu qua dò đoán. Có thể lưu fingerprint cùng những trường cần thiết để kiểm tra xung đột theo chính sách bảo mật của hệ thống.

## 6. Lưu trạng thái xử lý và response đã tạo

Một bảng idempotency có thể lưu những thông tin sau:

| Trường | Mục đích |
|---|---|
| `scope_key` | Phạm vi và khóa duy nhất của ý định. |
| `request_fingerprint` | Phát hiện cùng khóa nhưng payload khác. |
| `status` | `IN_PROGRESS`, `COMPLETED` hoặc trạng thái lỗi có thể retry. |
| `resource_id` | ID đơn hàng, giao dịch hoặc tài nguyên được tạo. |
| `response_code` | Mã kết quả đã trả cho caller, nếu cần replay response. |
| `response_body` hoặc `result_reference` | Kết quả đã lưu hoặc tham chiếu tới kết quả. |
| `created_at`, `completed_at` | Theo dõi vòng đời và chính sách lưu giữ. |
| `expires_at` | Thời điểm hết hiệu lực của khóa theo hợp đồng. |

Không phải hệ thống nào cũng cần lưu toàn bộ response. Nếu có thể tái tạo response ổn định từ `resource_id` và dữ liệu đã lưu, chỉ cần giữ tham chiếu. Nếu response có thông tin tại thời điểm xử lý mà sau này có thể thay đổi, lưu snapshot kết quả có thể phù hợp hơn.

Khóa cần ràng buộc unique ở nơi lưu trữ có tính nhất quán phù hợp. Kiểm tra bằng câu lệnh `SELECT` rồi mới `INSERT` mà không có unique constraint hoặc cơ chế khóa là chưa đủ: hai request đồng thời có thể cùng thấy khóa chưa tồn tại rồi cùng bắt đầu xử lý.

## 7. Tránh race condition khi hai request cùng khóa đến đồng thời

Một cách triển khai đơn giản có thể mắc lỗi:

1. Request A truy vấn và không thấy khóa.
2. Request B truy vấn và cũng không thấy khóa.
3. A bắt đầu tạo đơn.
4. B cũng bắt đầu tạo đơn.
5. Cả hai cùng ghi tác dụng phụ.

Để ngăn tình huống này, cần một thao tác chiếm quyền xử lý nguyên tử. Có thể dùng unique constraint trong database, `INSERT ... ON CONFLICT`, transaction với khóa phù hợp hoặc cơ chế claim có lease. Chỉ một request được quyền tạo bản ghi cho khóa; request còn lại đọc trạng thái của bản ghi đã tồn tại và áp dụng chính sách replay hoặc in-progress.

Ví dụ schema minh họa:

```sql
CREATE TABLE idempotency_record (
    scope_key VARCHAR(200) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    status VARCHAR(20) NOT NULL,
    resource_id VARCHAR(100),
    response_code INTEGER,
    response_body TEXT,
    created_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    expires_at TIMESTAMP,
    PRIMARY KEY (scope_key)
);
```

`scope_key` ở đây đã được tạo từ tenant, loại thao tác và idempotency key theo quy ước ứng dụng. DDL thực tế cần điều chỉnh kiểu dữ liệu, index, mã hóa, partition và thời gian lưu theo database đang dùng.

Khi hai request tranh cùng khóa, một request có thể tạo bản ghi thành công; request còn lại gặp xung đột unique và đọc bản ghi đã có. Không được xử lý lỗi unique như một lỗi chung rồi tạo một khóa mới để tiếp tục, vì điều đó phá vỡ mục đích chống trùng.

## 8. Phân biệt trạng thái đang xử lý, hoàn tất và có thể thử lại

Một bản ghi idempotency không nên chỉ có hai trạng thái “có” hoặc “không”. Cần biết request đang xử lý hay đã hoàn tất để quyết định phản hồi.

| Trạng thái | Ý nghĩa | Hành vi khi nhận lại cùng khóa |
|---|---|---|
| `IN_PROGRESS` | Một tiến trình đang giữ quyền xử lý. | Trả trạng thái đang xử lý, chờ có giới hạn hoặc cung cấp endpoint truy vấn. |
| `COMPLETED` | Tác dụng phụ và kết quả đã được ghi nhận thành công. | Replay kết quả đã lưu. |
| `RETRYABLE_FAILURE` | Thất bại được xác định là có thể thử lại mà chưa tạo tác dụng phụ không thể đảo ngược. | Cho phép tiếp tục theo chính sách retry đã định. |
| `FINAL_FAILURE` | Yêu cầu bị từ chối dứt điểm theo hợp đồng. | Replay cùng kết quả lỗi hoặc yêu cầu caller tạo ý định mới. |

Không phải mọi lỗi đều có thể retry. Lỗi xác thực, số tiền không hợp lệ hoặc thanh toán bị từ chối thường là kết quả nghiệp vụ cuối cùng cho request đó. Timeout khi gọi provider có thể là trạng thái không rõ kết quả: provider có thể đã thu tiền dù client không nhận response. Không được tự coi timeout là thất bại chắc chắn rồi gọi lại bằng một khóa mới.

Nếu dùng lease cho `IN_PROGRESS`, cần quy định thời hạn, cơ chế gia hạn và cách phục hồi khi worker chết. Khi lease hết hạn, một worker khác chỉ nên tiếp tục nếu có thể xác định an toàn rằng tác dụng phụ trước đó chưa xảy ra hoặc có cơ chế idempotency ở hệ thống tiếp theo.

## 9. Không nhầm “một lần giao message” với “một lần tác dụng phụ”

Message broker thường cung cấp giao hàng ít nhất một lần (at-least-once). Consumer có thể nhận lại cùng message nếu ACK chưa được ghi nhận. Vì vậy, consumer cần idempotent theo event ID hoặc message ID.

Một inbox/deduplication table có thể ghi nhận message đã xử lý. Trong cùng transaction với thay đổi nghiệp vụ, consumer kiểm tra và lưu event ID, rồi cập nhật trạng thái domain. Nếu event ID đã tồn tại, bỏ qua việc thực hiện lại và ACK message.

```java
interface ProcessedMessageRepository {
    boolean claim(String consumerName, String messageId);
}

interface AccountRepository {
    void apply(AccountChange change);
}

final class AccountChangeConsumer {
    private final ProcessedMessageRepository processed;
    private final AccountRepository accounts;

    AccountChangeConsumer(
            ProcessedMessageRepository processed,
            AccountRepository accounts) {
        this.processed = processed;
        this.accounts = accounts;
    }

    void handle(AccountChangeMessage message) {
        if (!processed.claim("account-change", message.messageId())) {
            return;
        }

        accounts.apply(message.change());
    }
}
```

Đoạn mã là phác thảo giao diện; trong triển khai thật, `claim` và `apply` phải tham gia cùng một transaction nếu chúng dùng cùng database. Nếu `claim` commit trước nhưng `apply` thất bại, lần giao lại có thể bị bỏ qua dù thay đổi tài khoản chưa xảy ra. Nếu `apply` commit trước nhưng ghi message ID thất bại, lần giao lại có thể áp dụng thay đổi lần nữa.

Điểm quan trọng là ghi nhận message đã xử lý và cập nhật nghiệp vụ phải có tính nguyên tử trong cùng ranh giới transaction, hoặc có một giao thức phục hồi tương đương. Một boolean `claim` trong bộ nhớ không đủ để bảo vệ consumer chạy trên nhiều instance.

## 10. Giới hạn của “exactly once”

Trong hệ thống phân tán, không thể chỉ dựa vào một lần gửi hoặc một lần nhận để bảo đảm một tác dụng phụ xảy ra đúng một lần. Request có thể bị gửi lại, response có thể bị mất và các hệ thống có thể không cùng tham gia một transaction.

Nhiều nền tảng quảng bá tính năng “exactly once” trong một phạm vi cụ thể, ví dụ giao nhận hoặc xử lý offset trong broker. Điều đó không tự động bảo đảm email chỉ gửi một lần, khoản thanh toán chỉ bị thu một lần hoặc database và provider ngoài luôn đồng bộ. Cần xác định phạm vi bảo đảm của công nghệ và các ranh giới nằm ngoài nó.

Một mục tiêu thực tế thường là:

- Giao message có thể lặp lại.
- Consumer xử lý idempotent theo message ID.
- Thay đổi database và ghi nhận đã xử lý được commit cùng nhau.
- Tác dụng phụ bên ngoài dùng idempotency key riêng hoặc cơ chế deduplication của provider.
- Có đối soát hoặc quy trình phục hồi cho trạng thái không rõ kết quả.

Như vậy, hệ thống có thể đạt hiệu quả nghiệp vụ tương đương “một lần” trong phạm vi được xác định, dù hạ tầng có thể giao lại nhiều lần. Hãy mô tả chính xác phạm vi đó thay vì tuyên bố chung chung rằng toàn bộ quy trình exactly-once.

## 11. Bảo đảm tác dụng phụ được ghi nhận đúng phạm vi bằng Transactional Outbox

Một lỗi phổ biến là cập nhật database rồi gửi message trong cùng một phương thức nhưng không có transaction chung:

1. Database commit đơn hàng thành công.
2. Gửi message thất bại do broker tạm ngừng.
3. Hệ thống có đơn hàng nhưng không có event để hệ thống khác xử lý.

Hoặc theo thứ tự ngược lại:

1. Message được gửi thành công.
2. Database rollback.
3. Consumer nhận event cho một đơn hàng chưa tồn tại.

Transactional Outbox giải quyết khoảng trống này bằng cách ghi thay đổi nghiệp vụ và một bản ghi outbox trong cùng transaction database. Một publisher riêng đọc outbox và gửi message. Publisher có thể gửi lặp nếu bị crash sau khi gửi nhưng trước khi đánh dấu đã gửi; vì vậy consumer vẫn cần idempotency.

```mermaid
flowchart TD
    A[Use case nhận yêu cầu] --> B[Transaction database]
    B --> C[Ghi đơn hàng]
    C --> D[Ghi outbox event]
    D --> E[Commit cùng transaction]
    E --> F[Outbox publisher đọc event]
    F --> G[Gửi tới broker]
    G --> H[Đánh dấu đã phát]
    G --> I[Consumer nhận message]
    I --> J[Deduplicate theo event ID]
    J --> K[Thay đổi nghiệp vụ và ghi inbox]
```

Outbox bảo đảm việc tạo event và thay đổi nghiệp vụ trong database cùng được commit hoặc cùng rollback. Nó không bảo đảm broker chỉ nhận đúng một bản. Consumer vẫn phải chịu được message lặp.

Outbox record nên có event ID ổn định, aggregate ID, event type, payload, thời điểm tạo và trạng thái phát. Publisher cần xử lý retry, backoff, quan sát lỗi và dọn bản ghi theo chính sách lưu giữ. Không đánh dấu event đã phát trước khi xác nhận broker đã nhận theo semantics của client đang dùng.

## 12. Kiểm soát tác dụng phụ ở dịch vụ thanh toán

Thanh toán là ví dụ có hậu quả lớn nếu retry sai. Giả sử client gửi yêu cầu thu 250.000 đồng. Provider đã tạo giao dịch, nhưng response bị timeout. Hệ thống không biết giao dịch đã thành công hay chưa.

Quy trình an toàn cần:

1. Tạo idempotency key ổn định cho ý định thanh toán.
2. Lưu yêu cầu và key trong hệ thống của mình.
3. Gửi key đó tới provider nếu provider hỗ trợ idempotency.
4. Khi retry, dùng lại đúng key và cùng payload nghiệp vụ.
5. Nếu provider trả lại giao dịch đã tạo, cập nhật trạng thái nội bộ bằng cùng transaction hoặc quy trình phục hồi.
6. Nếu kết quả vẫn không rõ, tra cứu giao dịch bằng reference hoặc thực hiện đối soát; không tự tạo key mới để thu lại.

```java
record ChargeCommand(
    String customerId,
    long amountMinor,
    String currency,
    String idempotencyKey
) {}

record ChargeResult(String providerTransactionId, ChargeStatus status) {}

interface PaymentProvider {
    ChargeResult charge(ChargeCommand command);
}
```

`amountMinor` biểu diễn đơn vị nhỏ nhất theo loại tiền; không mặc định mọi currency đều có hai chữ số thập phân. Hợp đồng phải nêu rõ currency và quy tắc biểu diễn số tiền. Key cần ổn định cho cùng một lần thanh toán, không phải một UUID mới cho mỗi lần retry.

Nếu provider không hỗ trợ idempotency hoặc tra cứu theo tham chiếu, hệ thống cần thiết kế giới hạn retry và quy trình đối soát thủ công/tự động. Không có một transaction database thông thường nào có thể rollback một khoản thu đã được provider ngoài thực hiện.

## 13. Phạm vi tác dụng phụ: một lần cho mỗi ý định hay một lần cho mỗi sự kiện?

“Chỉ xảy ra một lần” luôn cần câu hỏi tiếp theo: một lần trong phạm vi nào? Ví dụ một email xác nhận có thể được gửi:

- Một lần cho mỗi đơn hàng được xác nhận.
- Một lần cho mỗi lần đơn hàng chuyển từ trạng thái `PENDING` sang `CONFIRMED`.
- Một lần cho mỗi người nhận.
- Một lần cho mỗi event ID.

Những phạm vi này không giống nhau. Nếu đơn hàng được xác nhận lại sau khi hủy theo một quy trình cho phép, email mới có thể là một tác dụng phụ hợp lệ. Nếu deduplicate chỉ theo `orderId`, hệ thống có thể vô tình chặn email của lần xác nhận mới. Nếu deduplicate theo event ID nhưng publisher tạo event ID mới cho mỗi lần retry, email vẫn có thể bị gửi lặp.

Hãy xác định khóa deduplication theo ngữ nghĩa của tác dụng phụ. Với email xác nhận, có thể dùng `(order_id, confirmation_version, notification_type)`. Với một lần phát event, dùng event ID ổn định. Với thanh toán, dùng payment intent hoặc idempotency key của provider.

Không dùng chung một khóa cho nhiều loại tác dụng phụ nếu chúng có vòng đời khác nhau. Tạo đơn, thu tiền, gửi email và phát event là các hành động riêng; mỗi hành động có thể cần trạng thái, retry và deduplication riêng.

## 14. TDD cho hành vi retry an toàn

Hãy bắt đầu bằng các ví dụ có kết quả quan sát được. Với một use case tạo đơn, bộ test nên xác nhận:

1. Lần đầu với key mới tạo một đơn và trả biên nhận.
2. Cùng key, cùng payload trả lại cùng biên nhận.
3. Cùng key, payload khác bị từ chối.
4. Hai request đồng thời cùng key chỉ tạo một đơn.
5. Key khác nhau tạo hai ý định độc lập nếu các điều kiện nghiệp vụ cho phép.
6. Nếu xử lý thất bại trước khi có tác dụng phụ, trạng thái cho phép retry theo chính sách.
7. Nếu kết quả provider không rõ, hệ thống giữ trạng thái cần đối soát thay vì thu lại bằng key mới.
8. Tác dụng phụ như email hoặc event chỉ được phát theo đúng phạm vi đã định nghĩa.

### Test đơn vị: cùng key trả cùng kết quả

Giả sử `IdempotentOrderService` dùng một store và một cổng tạo đơn. Ví dụ sau minh họa hành vi caller mong đợi; tên interface có thể điều chỉnh theo kiến trúc dự án:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class IdempotentOrderServiceTest {

    @Test
    void returnsTheOriginalOrderForRepeatedRequest() {
        FakeOrderStore store = new FakeOrderStore();
        CountingOrderCreator creator = new CountingOrderCreator("order-91");
        IdempotentOrderService service = new IdempotentOrderService(store, creator);
        PlaceOrderCommand command = new PlaceOrderCommand(
            "tenant-1", "cart-17", "checkout-001"
        );

        OrderReceipt first = service.place(command);
        OrderReceipt second = service.place(command);

        assertEquals(first.orderId(), second.orderId());
        assertEquals(1, creator.callCount());
    }
}
```

Test xác nhận kết quả và số lần thực hiện hành động tạo đơn. `CountingOrderCreator` là test double đếm số lần gọi; `FakeOrderStore` mô phỏng lưu bản ghi idempotency. Trong test của use case, điều cần xác minh là không tạo đơn thứ hai cho cùng ý định.

### Test xung đột payload

```java
@Test
void rejectsSameKeyWhenRequestPayloadChanges() {
    IdempotentOrderService service = serviceWithEmptyStore();

    service.place(new PlaceOrderCommand(
        "tenant-1", "cart-17", "checkout-001"
    ));

    assertThrows(
        IdempotencyConflictException.class,
        () -> service.place(new PlaceOrderCommand(
            "tenant-1", "cart-18", "checkout-001"
        ))
    );
}
```

Test này bảo vệ nguyên tắc một khóa chỉ đại diện cho một payload. `IdempotencyConflictException` là kiểu lỗi minh họa; API có thể ánh xạ nó sang status code và error code riêng theo hợp đồng.

### Test key khác nhau vẫn là hai ý định

```java
@Test
void createsSeparateOrdersForDifferentKeys() {
    FakeOrderStore store = new FakeOrderStore();
    CountingOrderCreator creator = new CountingOrderCreator();
    IdempotentOrderService service = new IdempotentOrderService(store, creator);

    OrderReceipt first = service.place(command("checkout-001"));
    OrderReceipt second = service.place(command("checkout-002"));

    assertNotEquals(first.orderId(), second.orderId());
    assertEquals(2, creator.callCount());
}
```

Không nên chỉ test trường hợp gọi lặp cùng key. Nếu hệ thống deduplicate quá rộng, nó có thể chặn cả những hành động hợp lệ có key khác nhau. Test này xác nhận phạm vi khóa không làm mất ý định mới.

## 15. Kiểm tra đồng thời ở tầng có thể chứng minh tính nguyên tử

Unit test dùng fake đơn giản có thể kiểm tra logic xử lý khóa, nhưng không chứng minh unique constraint và transaction trong database thật hoạt động đúng. Đối với hai request đồng thời cùng key, cần integration test chạy trên adapter lưu trữ thực hoặc một hạ tầng có đặc tính tương đương.

Một test tích hợp có thể:

1. Tạo một database test mới hoặc dọn trạng thái trước khi chạy.
2. Dùng hai thread/barrier để gửi cùng một command và cùng idempotency key gần như đồng thời.
3. Chờ cả hai kết quả với timeout hữu hạn.
4. Xác nhận hai caller nhận cùng order ID hoặc một caller nhận trạng thái đang xử lý theo hợp đồng.
5. Truy vấn database và xác nhận chỉ có một đơn, một bản ghi idempotency và một ý định thanh toán.

Không dùng `Thread.sleep` để cố tạo cạnh tranh. Dùng `CountDownLatch`, `CyclicBarrier` hoặc công cụ đồng bộ tương ứng để hai lời gọi bắt đầu có kiểm soát. Test phải có timeout để không treo CI nếu có deadlock.

Nếu test chỉ chạy với một instance service và một fake repository được bảo vệ bằng `synchronized`, nó không chứng minh database hoặc nhiều instance ứng dụng có thể chống race condition. Chọn hạ tầng test đúng với rủi ro cần bảo vệ.

## 16. Kiểm thử outbox và consumer idempotent

Với outbox, cần kiểm tra ít nhất hai nhóm hành vi:

- Khi transaction tạo đơn commit, bản ghi đơn và outbox event cùng tồn tại.
- Khi transaction rollback, cả hai đều không tồn tại.
- Publisher có thể gửi lại event sau khi crash nhưng giữ nguyên event ID.
- Consumer nhận lại cùng event ID không áp dụng thay đổi nghiệp vụ lần thứ hai.
- Consumer xử lý event ID khác nhau như các sự kiện riêng biệt, ngay cả khi payload giống nhau nếu hợp đồng coi đó là hai sự kiện độc lập.

Test consumer nên kiểm tra trạng thái domain sau lần giao thứ nhất và sau lần giao lặp. Ví dụ nếu event `BalanceCredited` cộng 100.000 đồng, giao cùng event ID hai lần vẫn chỉ làm số dư tăng một lần. Giao một event ID khác với cùng số tiền có thể là một khoản ghi có mới và cần được áp dụng theo hợp đồng.

Hãy xác nhận việc ghi inbox và thay đổi số dư nằm trong cùng transaction. Nếu consumer phát email hoặc gọi API ngoài, database transaction không bao trùm được tác dụng phụ đó; cần outbox tiếp theo, idempotency của provider hoặc cơ chế deduplication riêng.

## 17. Chính sách hết hạn và lưu giữ idempotency key

Idempotency record không nhất thiết được lưu vĩnh viễn. Nhưng xóa record quá sớm có thể khiến một retry muộn tạo tác dụng phụ lần nữa. Chính sách hết hạn phải phù hợp với thời gian client, broker và hệ thống trung gian có thể gửi lại.

Khi thiết kế retention, cần xác định:

- Client có thể retry trong bao lâu?
- Broker có thể redeliver message sau bao lâu?
- Có job hoặc quy trình đối soát gửi lại request cũ không?
- Provider thanh toán giữ idempotency key trong thời gian nào?
- Sau khi record hết hạn, caller cần tạo key mới hay server vẫn giữ tombstone để từ chối key cũ?
- Dữ liệu response có chứa thông tin cá nhân hoặc nhạy cảm cần xóa sớm hơn metadata không?

Với tác dụng phụ tài chính, chỉ xóa idempotency record vì hết hạn thời gian không đủ nếu giao dịch vẫn có thể bị retry hoặc đối soát. Có thể giữ một dấu vết tối thiểu lâu hơn response đầy đủ để ngăn thực hiện lại. Thời hạn phải được thống nhất giữa caller, service và provider khi có nhiều hệ thống tham gia.

## 18. Quan sát và vận hành các yêu cầu lặp

Idempotency cần có khả năng quan sát để phân biệt retry bình thường với lỗi hoặc hành vi bất thường. Log và metric có thể ghi nhận:

- Số request mới, request replay và request bị xung đột payload.
- Số request gặp trạng thái `IN_PROGRESS` quá lâu.
- Số lần retry theo loại lỗi và provider.
- Số bản ghi outbox chờ phát hoặc phát lỗi.
- Số message bị deduplicate ở consumer.
- Thời gian hoàn tất và thời gian lưu giữ idempotency record.
- Số giao dịch ở trạng thái không rõ kết quả cần đối soát.

Không ghi idempotency key hoặc payload nhạy cảm vào log nếu chúng có thể làm lộ thông tin. Có thể log một định danh đã băm hoặc một correlation ID riêng, miễn là vẫn truy vết được request qua các dịch vụ theo chính sách bảo mật.

Metric cũng giúp phát hiện khóa bị dùng sai: cùng key nhưng payload xung đột tăng đột biến có thể cho thấy client tạo key không ổn định hoặc bug trong luồng retry. Nhiều record `IN_PROGRESS` quá hạn có thể cho thấy worker chết hoặc lease không được giải phóng.

## 19. Những lỗi thiết kế thường gặp

- **Tạo key mới mỗi lần retry:** server coi mỗi lần gửi là ý định mới và tạo thêm tác dụng phụ.
- **Chỉ lưu key, không lưu fingerprint:** cùng key với payload khác bị trả nhầm kết quả.
- **Không có unique constraint:** hai request đồng thời cùng xử lý và cùng tạo đơn.
- **Đánh dấu hoàn tất trước khi tác dụng phụ thành công:** retry bị bỏ qua dù nghiệp vụ chưa hoàn thành.
- **Ghi tác dụng phụ trước khi lưu idempotency record:** crash ở giữa có thể làm lần retry thực hiện lại tác dụng phụ.
- **Ghi dedupe record và cập nhật domain ở hai transaction riêng:** crash giữa hai bước làm mất hoặc nhân đôi hiệu quả.
- **Dùng cùng key cho nhiều loại hành động:** tạo đơn và gửi email có vòng đời khác nhau nhưng bị chặn lẫn nhau.
- **Dùng phạm vi khóa quá rộng:** một caller có thể vô tình chặn thao tác hợp lệ của caller khác.
- **Dùng phạm vi khóa quá hẹp:** retry đi qua instance hoặc tenant khác không được nhận diện.
- **Coi timeout là thất bại chắc chắn:** provider có thể đã hoàn tất tác dụng phụ.
- **Cho rằng outbox bảo đảm consumer chỉ nhận một lần:** publisher có thể gửi lại sau crash.
- **Xóa record quá sớm:** retry muộn tạo giao dịch hoặc thông báo trùng.
- **Test chỉ kiểm tra response:** bỏ sót đơn, khoản thu hoặc message bị tạo nhiều lần.

## 20. Quy trình TDD cho thao tác có tác dụng phụ và retry

Khi xây một lệnh có thể được gửi lại, hãy phát triển theo từng hành vi:

1. **Mô tả ý định nghiệp vụ:** xác định hành động nào được coi là cùng một ý định và hành động nào là mới.
2. **Định nghĩa phạm vi khóa:** tenant, caller, loại thao tác và idempotency key.
3. **Viết test Red cho lần gọi đầu:** xác nhận tác dụng phụ và kết quả mong đợi.
4. **Viết test Red cho retry:** cùng key, cùng payload phải trả cùng kết quả và không tạo tác dụng phụ thứ hai.
5. **Viết test cho xung đột:** cùng key, payload khác phải bị từ chối rõ ràng.
6. **Viết test cho key mới:** hành động hợp lệ mới không bị deduplicate nhầm.
7. **Cài đặt lưu trạng thái nguyên tử:** dùng unique constraint/transaction hoặc cơ chế claim tương ứng.
8. **Kiểm tra lỗi giữa chừng:** xác định trạng thái có thể retry, trạng thái cuối và trường hợp không rõ kết quả.
9. **Bổ sung integration test cạnh tranh:** xác nhận hai request đồng thời không tạo tác dụng phụ trùng.
10. **Bổ sung outbox/inbox hoặc provider idempotency:** khi quy trình đi qua nhiều hệ thống.
11. **Kiểm tra retention và replay:** bảo đảm khóa được giữ đủ lâu và response trả lại có ý nghĩa.
12. **Chạy hồi quy:** xác nhận hành vi nghiệp vụ cũ vẫn đúng và tác dụng phụ chỉ xảy ra trong phạm vi đã định.

```mermaid
flowchart TD
    A[Nhận command và idempotency key] --> B[Chuẩn hóa payload và tạo fingerprint]
    B --> C[Claim khóa trong transaction]
    C --> D{Khóa đã tồn tại?}
    D -->|Chưa| E[Thực hiện hành vi theo hợp đồng]
    E --> F[Lưu kết quả và trạng thái hoàn tất]
    F --> G[Trả response]
    D -->|Có| H{Fingerprint có giống?}
    H -->|Không| I[Từ chối xung đột]
    H -->|Có| J{Đã hoàn tất?}
    J -->|Có| K[Replay kết quả đã lưu]
    J -->|Chưa| L[Áp dụng chính sách IN_PROGRESS / retry]
```

Sơ đồ mô tả logic tổng quát. Với thao tác gọi provider ngoài, không thể giữ một transaction database mở rồi giả định provider và database commit nguyên tử. Hãy dùng idempotency key ở provider, lưu trạng thái trung gian và thiết kế phục hồi/đối soát phù hợp.

## 21. Checklist review tính lặp lại an toàn

Trước khi hoàn tất một use case có tác dụng phụ, hãy kiểm tra:

- [ ] Đã xác định thao tác nào có thể được gửi lại do timeout, retry hoặc redelivery chưa?
- [ ] Cùng một ý định có idempotency key ổn định không?
- [ ] Phạm vi khóa có bao gồm tenant/caller và loại thao tác phù hợp không?
- [ ] Cùng key nhưng payload khác có bị phát hiện và từ chối không?
- [ ] Việc claim khóa có nguyên tử khi nhiều request đến đồng thời không?
- [ ] Trạng thái `IN_PROGRESS`, `COMPLETED` và lỗi có thể retry được xử lý rõ chưa?
- [ ] Kết quả lần đầu có được lưu hoặc có thể tái tạo ổn định để replay không?
- [ ] Tác dụng phụ và bản ghi idempotency có được ghi nhận trong ranh giới transaction phù hợp không?
- [ ] Provider ngoài có hỗ trợ idempotency hoặc tra cứu giao dịch để xử lý timeout không?
- [ ] Outbox/inbox có cần thiết cho việc chuyển event và deduplicate consumer không?
- [ ] Test đã kiểm tra cả response, trạng thái và số lần tác dụng phụ chưa?
- [ ] Có integration test cho cạnh tranh, transaction và adapter thật chưa?
- [ ] Chính sách retention có dài hơn khoảng thời gian retry/redelivery có thể xảy ra không?
- [ ] Log/metric có hỗ trợ điều tra mà không làm lộ dữ liệu nhạy cảm không?

Làm rõ tính lặp lại an toàn giúp hệ thống chịu được timeout, retry và message giao lại mà không nhân đôi đơn hàng, khoản thu hoặc thông báo. Hợp đồng cần xác định một ý định được nhận diện trong phạm vi nào, cùng khóa nhưng payload khác được xử lý ra sao, trạng thái được lưu thế nào và tác dụng phụ nào được phép xảy ra. Khi các quy tắc đó được chuyển thành test ở unit, integration và contract test phù hợp, TDD giúp nhóm xây các luồng có tác dụng phụ với phản hồi nhanh, có thể phục hồi và đáng tin cậy hơn.
