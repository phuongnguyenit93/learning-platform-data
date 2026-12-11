# Giảm tác động khi dịch vụ phụ thuộc bị chậm hoặc gián đoạn

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân loại dependency theo mức độ quan trọng đối với use case và khả năng suy giảm chức năng.
- Phân tích cách latency, timeout và lỗi của một dịch vụ lan truyền qua các thành phần gọi nó.
- Thiết kế timeout, deadline và retry budget phù hợp với ngân sách thời gian đầu-cuối.
- Dùng circuit breaker, bulkhead, bounded queue và load shedding để cô lập sự cố.
- Chọn fallback, cache hoặc xử lý bất đồng bộ mà không làm sai invariant nghiệp vụ.
- Giữ hợp đồng ổn định khi thay đổi cách triển khai và chính sách phục hồi.
- Kiểm thử hành vi khi dependency chậm, mất kết nối, trả lỗi hoặc phục hồi.
- Theo dõi độ trễ, tỷ lệ lỗi và mức suy giảm chức năng bằng metric, log và trace.

## 1. Tình huống: Checkout phụ thuộc vào nhiều dịch vụ

Một ứng dụng bán hàng có use case checkout. Khi khách hàng xác nhận đơn, hệ thống cần phối hợp với một số dịch vụ:

- Pricing cung cấp giá và chính sách giảm giá.
- Inventory kiểm tra và giữ hàng.
- Payment thực hiện thanh toán hoặc xác thực khoản tiền.
- Shipping ước tính phương thức và chi phí giao hàng.
- Recommendation cung cấp gợi ý sản phẩm.
- Notification gửi xác nhận cho khách hàng.

Các dependency không có cùng mức độ quan trọng. Checkout không thể xác nhận một đơn với giá sai hoặc bỏ qua quy tắc tồn kho. Nhưng nếu Recommendation chậm, ứng dụng vẫn có thể hoàn tất checkout mà không hiển thị gợi ý. Notification có thể được gửi sau khi đơn hàng đã được lưu.

Nếu tất cả lời gọi đều chạy tuần tự và không có giới hạn thời gian, một dịch vụ chậm có thể giữ thread, connection và request context quá lâu. Nếu mọi lỗi đều làm toàn bộ checkout thất bại, trải nghiệm bị ảnh hưởng bởi cả những tính năng không thiết yếu.

Mục tiêu thiết kế là giữ hợp đồng cộng tác rõ ràng và giới hạn phạm vi tác động khi một dependency suy giảm. Thành phần gọi cần biết dependency có thể trả kết quả gì, mất bao lâu, lỗi nào có thể thử lại và trạng thái nào cần xử lý tiếp.

~~~mermaid
flowchart TD
    U[Customer checkout request] --> C[Checkout application]
    C --> P[Pricing]
    C --> I[Inventory]
    C --> Pay[Payment]
    C --> S[Shipping quote]
    C --> R[Recommendation]
    C --> N[Notification]
    P --> C
    I --> C
    Pay --> C
    S --> C
    R --> C
    N --> C
~~~

Sơ đồ mô tả các dependency của use case. Trong triển khai thực tế, một số bước có thể chạy song song hoặc được chuyển thành workflow bất đồng bộ. Cần quyết định dựa trên invariant và ngân sách thời gian, không chỉ dựa trên việc có thể tạo thêm thread.

## 2. Xác định mức độ quan trọng của dependency

Trước khi chọn pattern phục hồi, hãy xác định use case cần dependency để bảo đảm điều gì.

| Dependency | Vai trò trong checkout | Cách xử lý khi lỗi |
| --- | --- | --- |
| Pricing | Cung cấp giá và điều kiện áp dụng | Không tự đoán giá; dùng báo giá còn hiệu lực nếu contract cho phép, nếu không thì dừng checkout. |
| Inventory | Bảo đảm khả năng giữ hàng | Không xác nhận đã giữ hàng khi chưa có kết quả; có thể chuyển sang trạng thái chờ. |
| Payment | Thực hiện hoặc xác nhận thanh toán | Không đánh dấu đã thanh toán khi kết quả chưa xác định; đối soát bằng attempt/key. |
| Shipping quote | Cung cấp lựa chọn và giá giao hàng | Có thể dùng lựa chọn mặc định đã được phê duyệt nếu quy tắc cho phép. |
| Recommendation | Gợi ý sản phẩm | Bỏ qua gợi ý và tiếp tục checkout. |
| Notification | Gửi thông báo sau khi đơn được tạo | Ghi nhận việc cần gửi và xử lý nền; không rollback đơn chỉ vì email chậm. |

### 2.1. Dependency bắt buộc và dependency tùy chọn

Một dependency là bắt buộc đối với một quyết định khi use case không thể đưa ra quyết định đúng nếu thiếu thông tin hoặc bảo đảm mà dependency cung cấp.

Một dependency là tùy chọn đối với một luồng khi có thể bỏ qua hoặc thay thế bằng fallback đã được nghiệp vụ chấp thuận mà không vi phạm invariant.

Không nên phân loại một dịch vụ là tùy chọn chỉ vì nó thường chậm. Ví dụ, Pricing có thể có cache, nhưng chỉ được dùng giá cache nếu báo giá còn hiệu lực và contract cho phép. Một giá cũ có thể khiến hệ thống bán sai giá.

### 2.2. Phân loại theo hành động khi lỗi

Có thể dùng bốn nhóm:

1. **Fail closed:** dừng hành động khi không thể bảo đảm điều kiện quan trọng.
2. **Degrade gracefully:** bỏ một phần chức năng và tiếp tục phần còn lại.
3. **Defer:** ghi nhận công việc để xử lý sau.
4. **Use bounded fallback:** dùng dữ liệu hoặc kết quả dự phòng có giới hạn và có quy tắc rõ.

Mỗi dependency nên có một chính sách được công bố. Không để mỗi consumer tự quyết định cách diễn giải timeout hoặc lỗi.

## 3. Vẽ đường lan truyền latency

Một request có thể gọi nhiều dependency tuần tự hoặc song song. Thời gian phản hồi tổng phụ thuộc vào cách phối hợp đó.

### 3.1. Gọi tuần tự

Nếu Checkout gọi Pricing, rồi Inventory, rồi Payment:

$$
T_{total} \approx T_{pricing} + T_{inventory} + T_{payment}
$$

Nếu mỗi dependency có thời gian chờ cao, tổng latency dễ vượt ngân sách của request.

### 3.2. Gọi song song

Nếu hai dependency độc lập có thể chạy song song:

$$
T_{parallel} \approx \max(T_1, T_2)
$$

Điều này có thể giảm thời gian chờ, nhưng không loại bỏ vấn đề dependency chậm. Request vẫn phải chờ dependency chậm nhất trong nhóm bắt buộc, và các lời gọi song song có thể làm tăng tải đồng thời lên provider.

### 3.3. Fan-out làm tăng xác suất gặp ít nhất một lỗi

Giả sử một request cần nhiều dependency độc lập và mỗi dependency có xác suất lỗi nhỏ. Khi số dependency bắt buộc tăng, xác suất toàn bộ request gặp ít nhất một lỗi cũng tăng.

Nếu xác suất thành công của mỗi dependency là \(p_i\), và giả định độc lập, xác suất tất cả cùng thành công là:

$$
P(success) = \prod_{i=1}^{n} p_i
$$

Đây chỉ là mô hình minh họa. Trong thực tế, lỗi có thể tương quan do cùng network, region, database hoặc đợt quá tải. Vì vậy, không nên chỉ nhân các tỷ lệ lỗi độc lập để dự đoán availability.

### 3.4. Lập sơ đồ phụ thuộc và ngân sách thời gian

Với mỗi request, ghi:

- Dependency được gọi.
- Gọi tuần tự hay song song.
- Deadline của caller.
- Timeout của từng dependency.
- Retry và thời gian backoff.
- Thời gian dành cho xử lý nội bộ và trả response.
- Fallback hoặc trạng thái trung gian khi hết thời gian.

Sơ đồ này giúp phát hiện một dependency có thể tiêu hết toàn bộ thời gian request trước khi các bước sau được chạy.

## 4. Thiết kế timeout và deadline

Timeout giới hạn thời gian chờ cho một thao tác. Deadline là thời điểm cuối cùng mà toàn bộ use case phải hoàn tất hoặc chuyển sang trạng thái phù hợp.

Một timeout ở tầng HTTP không tự bảo đảm tổng thời gian use case được giới hạn. Nếu mỗi dependency có timeout riêng dài hơn thời gian caller còn lại, request có thể tiếp tục chạy sau khi client đã bỏ cuộc.

### 4.1. Timeout theo từng tầng

Các timeout thường cần phân biệt:

- Connection timeout: thời gian thiết lập kết nối.
- TLS/handshake timeout: thời gian hoàn tất bắt tay bảo mật nếu client hỗ trợ cấu hình riêng.
- Response/read timeout: thời gian chờ dữ liệu phản hồi.
- Pool acquisition timeout: thời gian chờ lấy connection từ pool.
- Overall deadline: ngân sách tổng của use case.

Đặt timeout quá lớn giữ tài nguyên lâu khi dependency bị treo. Đặt quá nhỏ tạo lỗi giả khi hệ thống vẫn đang xử lý trong giới hạn bình thường. Hãy chọn từ SLO, latency percentile, yêu cầu nghiệp vụ và thời gian caller cho phép.

### 4.2. Propagate deadline

Khi một service gọi service khác, truyền deadline hoặc remaining time nếu giao thức hỗ trợ. Dependency phía dưới phải biết còn bao nhiêu thời gian để xử lý.

Ví dụ:

~~~java
Duration remaining = deadline.remainingTime();

if (remaining.isZero() || remaining.isNegative()) {
    throw new RequestDeadlineExceededException();
}

Duration dependencyTimeout = min(
    configuredPaymentTimeout,
    remaining.minus(internalResponseReserve)
);

paymentClient.authorize(request, dependencyTimeout);
~~~

Đây là pseudocode minh họa. Cách truyền deadline phụ thuộc HTTP client, RPC framework hoặc message protocol.

Không đặt timeout cho dependency bằng toàn bộ deadline nếu caller còn cần thời gian để xử lý response, commit trạng thái và trả kết quả.

### 4.3. Dành thời gian cho xử lý nội bộ

Giả sử request có deadline 2 giây. Không nên cấp cả 2 giây cho Payment rồi mới bắt đầu lưu kết quả. Hãy chia ngân sách cho:

- Xác thực và đọc dữ liệu nội bộ.
- Pricing và Inventory.
- Payment.
- Lưu trạng thái, phát outbox event và tạo response.

Các con số cụ thể phải dựa trên đo đạc và SLO của hệ thống. Bảng dưới chỉ là ví dụ phân bổ:

| Công đoạn | Ngân sách minh họa |
| --- | ---: |
| Đọc dữ liệu và validation | 150 ms |
| Pricing | 250 ms |
| Inventory | 300 ms |
| Payment | 700 ms |
| Lưu kết quả và response | 300 ms |
| Dự phòng | 300 ms |
| Tổng | 2.000 ms |

Không cộng retry như thời gian miễn phí. Mọi lần thử và backoff đều tiêu thụ cùng ngân sách tổng.

## 5. Retry có giới hạn

Retry hữu ích khi lỗi tạm thời và thao tác có thể lặp an toàn. Retry sai cách có thể khuếch đại sự cố.

### 5.1. Chỉ retry lỗi phù hợp

Có thể cân nhắc retry:

- Lỗi kết nối tạm thời khi biết request chưa được tiếp nhận.
- Một số lỗi 429 theo Retry-After.
- Một số lỗi 5xx khi semantics provider cho phép.
- Lỗi tạm thời ở tầng transport hoặc service discovery.

Không tự động retry:

- Validation error.
- Business rejection.
- Authentication/authorization error không thể tự phục hồi.
- Request không idempotent khi không có cơ chế chống lặp.
- Kết quả chưa xác định nếu retry có thể tạo side effect thứ hai.

### 5.2. Exponential backoff và jitter

Backoff tăng khoảng chờ giữa các lần thử. Jitter thêm độ ngẫu nhiên để nhiều client không retry cùng một thời điểm.

Ví dụ công thức:

$$
delay_k = random(0, \min(cap, base \times 2^k))
$$

Giới hạn số lần thử và overall deadline. Công thức này chỉ là một biến thể full jitter; chọn thuật toán theo thư viện và chính sách hệ thống.

### 5.3. Retry budget

Một dependency policy nên định nghĩa:

- Maximum attempts.
- Maximum elapsed time.
- Các loại lỗi được retry.
- Backoff và jitter.
- Idempotency key.
- Hành vi khi hết budget.

Không để nhiều tầng cùng retry độc lập. Nếu API gateway thử 3 lần, application thử 3 lần và SDK thử 3 lần, một yêu cầu ban đầu có thể tạo đến 27 lần gọi ở tầng cuối.

### 5.4. Idempotency

Với thao tác có side effect như capture payment, reserve inventory hoặc tạo shipment, retry cần một định danh ổn định cho cùng một ý định.

Consumer tạo hoặc lưu idempotency key cho payment attempt. Mọi lần thử lại cùng attempt phải dùng cùng key và cùng payload logic. Provider hoặc adapter cần bảo đảm request trùng không tạo side effect mới, hoặc có quy trình đối soát tương đương.

Không dùng cùng key cho hai ý định nghiệp vụ khác nhau. Không tạo key mới chỉ vì response bị timeout.

## 6. Circuit breaker

Circuit breaker theo dõi lỗi của dependency và tạm ngăn các lời gọi mới khi dependency có dấu hiệu không khỏe.

Ba trạng thái thường gặp:

- **Closed:** lời gọi được phép đi qua; bộ đếm hoặc cửa sổ thống kê theo dõi lỗi.
- **Open:** lời gọi bị chặn nhanh trong một khoảng thời gian.
- **Half-open:** một số probe được phép thử để đánh giá dependency đã phục hồi chưa.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: lỗi vượt ngưỡng
    Open --> HalfOpen: hết thời gian chờ
    HalfOpen --> Closed: probe thành công
    HalfOpen --> Open: probe thất bại
~~~

### 6.1. Circuit breaker bảo vệ điều gì?

Khi Payment đang chậm, tiếp tục gửi request có thể:

- Giữ thread và connection trong thời gian dài.
- Tăng số request đang chờ.
- Làm đầy queue và connection pool.
- Tạo thêm tải khiến provider phục hồi chậm hơn.

Circuit breaker ngăn request mới tiếp tục dồn vào dependency đang lỗi. Nó không sửa dependency, không thay thế timeout và không bảo đảm thao tác đã gửi trước đó thành công hay thất bại.

### 6.2. Chọn ngưỡng phù hợp

Ngưỡng có thể dựa trên:

- Tỷ lệ lỗi trong cửa sổ thời gian.
- Số lỗi liên tiếp.
- Slow-call rate và slow-call duration.
- Minimum number of calls để tránh quyết định từ quá ít mẫu.
- Open duration và số probe ở Half-open.

Không dùng một ngưỡng chung cho mọi dependency. Một dịch vụ có traffic thấp cần cách tính khác dịch vụ có traffic rất cao.

### 6.3. Phân loại lỗi cho circuit breaker

Không phải mọi exception đều nên tính là lỗi dependency:

- Business rejection thường không phải lỗi hạ tầng.
- Validation error do consumer gửi sai không nên làm mở circuit.
- Timeout và connection failure thường là tín hiệu dependency suy giảm.
- Authentication failure có thể là cấu hình sai cần cảnh báo và xử lý riêng.

Nếu circuit breaker đếm mọi lỗi như nhau, một đợt input không hợp lệ có thể làm ngừng gọi một provider vẫn khỏe.

## 7. Bulkhead và cô lập tài nguyên

Bulkhead giới hạn tài nguyên mà một dependency hoặc nhóm tác vụ có thể sử dụng. Ý tưởng là sự cố của một vùng không chiếm hết tài nguyên của các vùng khác.

Ví dụ:

- Payment có connection pool riêng.
- Recommendation chạy trên executor riêng với concurrency thấp.
- Notification có queue riêng.
- Một tenant không được chiếm toàn bộ worker của hệ thống.

### 7.1. Thread pool isolation

Nếu Recommendation chậm và dùng chung executor với Payment, các tác vụ gợi ý có thể chiếm hết thread. Khi đó Payment cũng bị chậm dù provider thanh toán vẫn khỏe.

Tách pool hoặc giới hạn concurrency giúp giảm tác động chéo.

### 7.2. Connection pool isolation

Một dependency bị treo có thể giữ connection. Nếu tất cả dependency dùng chung pool nhỏ, một dịch vụ lỗi có thể làm cạn connection của dịch vụ khác.

Có thể dùng pool riêng hoặc giới hạn connection theo host, nhưng phải cân đối tổng số connection và giới hạn của hạ tầng.

### 7.3. Queue phải có giới hạn

Queue vô hạn không loại bỏ quá tải; nó chỉ biến quá tải thành latency và memory growth. Dùng bounded queue, giới hạn concurrency và chính sách từ chối hoặc trì hoãn rõ ràng.

Khi queue đầy:

- Từ chối nhanh tác vụ không thiết yếu.
- Trả trạng thái retryable nếu caller có thể thử lại an toàn.
- Ghi nhận công việc bền vững nếu không được phép mất.
- Không âm thầm bỏ một giao dịch nghiệp vụ quan trọng.

### 7.4. Bulkhead không thay thế backpressure

Bulkhead giới hạn tài nguyên. Backpressure truyền tín hiệu rằng consumer không thể nhận thêm công việc ở tốc độ hiện tại. Với stream hoặc message consumer, có thể giảm pull rate, pause partition hoặc giới hạn prefetch.

## 8. Graceful degradation và fallback

Graceful degradation cho phép hệ thống duy trì phần chức năng cốt lõi khi một dependency tùy chọn bị lỗi.

Ví dụ:

- Recommendation không sẵn sàng: bỏ phần gợi ý.
- Notification chậm: ghi outbox và gửi sau.
- Shipping quote chậm: dùng phương thức mặc định chỉ khi nghiệp vụ cho phép.
- Pricing chậm: chỉ dùng cached quote còn hiệu lực và đúng phiên bản chính sách; nếu không thì dừng checkout.
- Payment không rõ kết quả: hiển thị đang xử lý và đối soát, không giả định thất bại.

### 8.1. Fallback phải giữ semantics

Fallback không nên trả một giá trị giả chỉ để request thành công.

Ví dụ, nếu Recommendation lỗi, trả danh sách rỗng có thể hợp lệ vì gợi ý là tùy chọn. Nếu Inventory lỗi, trả số lượng tồn mặc định bằng 100 là sai vì nó tạo một bảo đảm không có căn cứ.

Hãy xác định:

- Fallback có được nghiệp vụ chấp thuận không?
- Dữ liệu có thời hạn sử dụng không?
- Có thể phân biệt kết quả thật và kết quả dự phòng không?
- Có cần hiển thị cho người dùng trạng thái suy giảm không?
- Có ảnh hưởng invariant hoặc quyền lợi khách hàng không?

### 8.2. Stale cache

Cache cũ có thể giúp duy trì chức năng khi dependency lỗi. Nhưng stale data phải có giới hạn:

- TTL tối đa.
- Timestamp hoặc version dữ liệu.
- Điều kiện cho phép dùng stale.
- Cách làm mới sau phục hồi.
- Hành vi khi dữ liệu vượt TTL.

Không dùng stale data cho quyết định cần tính nhất quán mạnh nếu nghiệp vụ không cho phép.

### 8.3. Fallback không được che giấu sự cố

Nếu mọi lỗi đều trả dữ liệu mặc định mà không có metric hoặc log, dependency có thể hỏng lâu mà không ai nhận ra. Ghi nhận số lần fallback, tuổi dữ liệu, thời gian suy giảm và tỷ lệ request bị ảnh hưởng.

## 9. Chuyển công việc sang bất đồng bộ

Một số tác vụ không cần hoàn thành trước khi trả response cho người dùng:

- Gửi email hoặc SMS.
- Cập nhật analytics.
- Tạo báo cáo.
- Đồng bộ hệ thống phụ trợ.
- Gửi webhook.

Có thể ghi nhận công việc trong outbox hoặc queue và xử lý nền. Use case chính chỉ trả thành công sau khi trạng thái nghiệp vụ cốt lõi đã được commit.

~~~mermaid
flowchart TD
    A[Checkout request] --> B[Save order and outbox in one transaction]
    B --> C[Return order accepted]
    C --> D[Background publisher]
    D --> E[Message broker]
    E --> F[Notification worker]
    E --> G[Analytics worker]
~~~

### 9.1. Transactional outbox

Nếu cập nhật Order và publish message là hai thao tác riêng, có thể xảy ra:

- Order commit nhưng publish thất bại.
- Message được publish nhưng transaction Order rollback.

Outbox ghi business change và message record trong cùng local transaction. Một worker phát message sau đó. Worker có thể publish lặp nên consumer cần idempotency/inbox.

### 9.2. Queue và dead-letter

Message lỗi có thể được retry có giới hạn rồi chuyển sang dead-letter queue. Dead-letter cần:

- Lý do lỗi và số lần thử.
- Event ID, correlation ID và schema version.
- Quy trình xem xét, sửa dữ liệu hoặc replay.
- Quyền truy cập và thời hạn lưu phù hợp.

Không replay hàng loạt message trước khi xác minh side effect và idempotency của consumer.

### 9.3. Công bố trạng thái workflow

Khi tác vụ chuyển sang nền, API nên phân biệt:

- Request được chấp nhận.
- Workflow đang xử lý.
- Workflow hoàn tất.
- Workflow thất bại và cần can thiệp.

Không trả “đã gửi email” khi thực tế mới chỉ ghi một message vào outbox.

## 10. Giữ hợp đồng ổn định khi dependency thay đổi

Consumer nên phụ thuộc vào port thể hiện capability và semantics cần thiết:

~~~java
public interface ShippingQuoteProvider {
    ShippingQuote quote(ShippingRequest request, Deadline deadline);
}
~~~

Adapter chịu trách nhiệm gọi provider cụ thể và chuyển đổi lỗi. Nếu provider mới có API khác, consumer không cần biết thay đổi đó nếu hợp đồng và semantics vẫn giữ nguyên.

Tuy nhiên, adapter không thể tạo ra bảo đảm mà provider không có. Nếu provider mới không hỗ trợ idempotency, consistency hoặc latency cần thiết, phải điều chỉnh workflow hoặc contract một cách tường minh.

### 10.1. Không để resilience policy rải rác trong consumer

Nếu mỗi use case tự chọn timeout, retry và fallback, cùng một dependency có thể bị gọi với chính sách mâu thuẫn. Đặt policy tại adapter/client boundary hoặc một resilience component có owner rõ.

Consumer vẫn cần biết kết quả nghiệp vụ: unavailable, pending, unknown hoặc fallback. Nó không nhất thiết phải biết số lần retry nội bộ của HTTP client.

### 10.2. Không che giấu khác biệt quan trọng

Adapter cần công bố những giới hạn có ảnh hưởng đến quyết định:

- Provider có thể trả Pending thay vì kết quả cuối.
- Kết quả có thể chưa xác định sau timeout.
- Dữ liệu có thể eventual consistent.
- Retry cần idempotency key.
- Một số lỗi không được tự động retry.

Abstraction tốt ẩn cách gọi cụ thể nhưng giữ nguyên semantics mà consumer cần.

## 11. Kịch bản phân tích: Recommendation chậm và Payment gián đoạn

Xét hai sự cố xảy ra cùng lúc:

1. Recommendation phản hồi sau 4 giây, trong khi deadline checkout là 2 giây.
2. Payment thỉnh thoảng timeout sau khi request đã được gửi.

### 11.1. Recommendation

Recommendation không quyết định tính hợp lệ của đơn hàng. Vì vậy:

- Đặt timeout ngắn hơn deadline checkout.
- Dùng bulkhead riêng để request gợi ý không chiếm thread của checkout.
- Nếu hết timeout, bỏ gợi ý hoặc dùng cache trong TTL cho phép.
- Ghi metric về fallback và latency.
- Không retry nhiều lần trong request checkout.

Checkout tiếp tục với các bước bắt buộc.

### 11.2. Payment

Payment có side effect tài chính. Timeout không cho biết giao dịch đã được thực hiện hay chưa:

- Lưu payment attempt và idempotency key trước hoặc cùng quy trình điều phối phù hợp.
- Khi timeout sau khi gửi, chuyển trạng thái thành PaymentOutcomeUnknown.
- Không tạo một attempt mới với key khác chỉ để thử lại.
- Query provider, chờ webhook hoặc chạy reconciliation.
- Chỉ đánh dấu Paid hoặc Declined khi có bằng chứng đáng tin cậy.

Nếu circuit breaker mở, lời gọi mới có thể bị chặn trước khi gửi. Trạng thái đó khác với một request đã gửi nhưng mất response; consumer cần phân biệt hai trường hợp.

### 11.3. Ma trận quyết định

| Sự cố | Hành động | Checkout response |
| --- | --- | --- |
| Recommendation timeout | Bỏ gợi ý hoặc dùng cache hợp lệ | Tiếp tục checkout |
| Pricing timeout, không có quote hợp lệ | Dừng bước xác nhận giá | Báo chưa thể hoàn tất |
| Inventory timeout sau khi gửi reserve | Kiểm tra reservation theo key; không giả định đã giữ | Chờ xác minh hoặc thử lại an toàn |
| Payment timeout sau khi gửi | Giữ attempt và đối soát | Đang xử lý/chưa xác định |
| Notification queue chậm | Giữ outbox và retry nền | Đơn vẫn được xác nhận nếu commit nghiệp vụ đã hoàn tất |

## 12. Observability: biết dependency đang suy giảm

Resilience pattern không có ích nếu không thể biết nó đang kích hoạt và ảnh hưởng ra sao.

### 12.1. Metrics

Theo dõi theo từng dependency:

- Request count và success/error rate.
- Latency p50, p95 và p99.
- Timeout count.
- Retry attempts và retry exhaustion.
- Circuit breaker state transitions.
- Bulkhead rejected calls.
- Connection pool utilization.
- Queue depth và oldest message age.
- Fallback count và stale data age.
- Workflow ở trạng thái pending/unknown quá lâu.

Không chỉ nhìn latency trung bình. Một dependency có p50 tốt nhưng p99 rất cao vẫn có thể làm nhiều request vượt deadline.

### 12.2. Logs và tracing

Ghi correlation ID, dependency name, operation, attempt number, timeout/deadline còn lại và outcome category. Tránh ghi credential, token hoặc payload nhạy cảm.

Distributed trace nên cho biết:

- Span nào gọi dependency.
- Dependency mất bao lâu.
- Request bị retry hay circuit breaker chặn.
- Fallback nào được dùng.
- Workflow chuyển sang trạng thái nào.

### 12.3. SLO và error budget

SLO có thể áp dụng cho:

- Tỷ lệ checkout hoàn tất trong thời gian mục tiêu.
- Tỷ lệ request bị timeout.
- Thời gian xử lý outbox/message.
- Thời gian tối đa một payment attempt ở trạng thái unknown.
- Tỷ lệ fallback được kích hoạt.

Đặt alert theo tác động đến người dùng và workflow, không chỉ theo việc circuit breaker chuyển trạng thái. Một dependency tùy chọn có thể lỗi mà checkout vẫn ổn; ngược lại, payment unknown kéo dài có thể cần cảnh báo dù request API đã trả nhanh.

## 13. Kiểm thử khi dependency chậm hoặc gián đoạn

Unit test với fake phù hợp để kiểm tra phản ứng của consumer. Integration test với mock server hoặc test environment xác minh timeout, transport và mapping. Failure injection kiểm tra hành vi khi hệ thống đang chạy.

### 13.1. Unit test consumer

Kiểm tra:

- Recommendation timeout dẫn đến bỏ gợi ý.
- Pricing không có quote hợp lệ dẫn đến dừng checkout.
- Payment outcome unknown không đánh dấu Paid hoặc Declined.
- Notification failure không rollback order đã commit.

### 13.2. Adapter test với mock server

Giả lập:

- Response chậm hơn timeout.
- Connection reset.
- HTTP 429 và Retry-After.
- HTTP 5xx.
- JSON thiếu field hoặc schema version mới.
- Response thành công sau lần retry.

Kiểm tra adapter phân loại lỗi theo contract và không để provider exception lan ra consumer.

### 13.3. Test retry và deadline

Dùng clock giả hoặc scheduler điều khiển được:

- Tổng retry không vượt deadline.
- Backoff có giới hạn.
- Jitter không làm vượt ngân sách.
- Hết budget thì trả kết quả đúng semantics.
- Retry cùng payment attempt giữ nguyên idempotency key.

### 13.4. Test circuit breaker

- Đủ lỗi thì mở circuit.
- Request bị chặn không gọi provider.
- Sau open duration, probe được phép.
- Thành công đóng circuit.
- Thất bại mở lại circuit.
- Business rejection không bị tính nhầm là lỗi hạ tầng.

### 13.5. Test bulkhead và load shedding

- Một dependency chậm không chiếm hết executor của dependency khác.
- Queue đầy dẫn đến hành vi từ chối hoặc defer đã định.
- Connection pool không bị cạn do một provider.
- Request quan trọng vẫn có tài nguyên trong giới hạn thiết kế.

### 13.6. Failure injection trong môi trường tích hợp

Có thể dùng proxy hoặc công cụ fault injection để:

- Tăng latency.
- Drop packet hoặc reset connection.
- Trả lỗi có kiểm soát.
- Làm broker chậm hoặc unavailable.
- Dừng worker rồi khởi động lại.

Thực hiện trong môi trường có kiểm soát, giới hạn phạm vi và có tiêu chí dừng. Xác minh hệ thống phục hồi, không chỉ xác minh request thất bại.

## 14. Quy trình thiết kế cho một dependency mới

1. **Xác định capability:** consumer cần điều gì từ dependency?
2. **Phân loại mức quan trọng:** bắt buộc, tùy chọn, có thể defer hay có fallback?
3. **Định nghĩa port:** input, output, lỗi, timing và consistency semantics.
4. **Đặt deadline:** xác định ngân sách đầu-cuối và thời gian dành cho xử lý nội bộ.
5. **Đặt timeout:** connection, response, pool acquisition và overall deadline.
6. **Thiết kế retry:** lỗi nào retry được, số lần, backoff, jitter và idempotency.
7. **Cô lập tài nguyên:** thread pool, connection pool, concurrency và queue limit.
8. **Chọn circuit breaker:** failure/slow-call threshold, open duration và probe policy.
9. **Xác định fallback:** dữ liệu nào có thể stale, TTL bao lâu và khi nào phải fail closed.
10. **Thiết kế phục hồi:** outbox, reconciliation, dead-letter và manual intervention khi cần.
11. **Viết tests:** success, timeout, connection failure, duplicate, recovery và load shedding.
12. **Thêm observability:** metric, trace, alert và workflow state.
13. **Diễn tập sự cố:** xác minh tác động và thời gian phục hồi trong môi trường an toàn.

## 15. Những sai lầm thường gặp

**Không đặt timeout.** Một dependency treo có thể giữ thread và connection vô thời hạn. Đặt timeout theo deadline và SLO.

**Đặt mọi timeout bằng nhau.** Các dependency có semantics và latency khác nhau. Đặt ngân sách theo vai trò và phần thời gian còn lại.

**Retry không giới hạn.** Retry có thể làm dependency quá tải hơn. Dùng retry budget, backoff, jitter và deadline.

**Retry ở nhiều tầng.** Số lần gọi có thể nhân lên. Chọn một nơi sở hữu retry policy và công bố semantics.

**Retry thao tác không idempotent.** Có thể tạo giao dịch hoặc side effect trùng. Dùng key ổn định hoặc reconciliation.

**Mở circuit vì business rejection.** Input hoặc nghiệp vụ bị từ chối không chứng minh provider đang lỗi. Phân loại exception.

**Dùng fallback giả cho dữ liệu quan trọng.** Giá hoặc tồn kho mặc định có thể vi phạm invariant. Chỉ dùng fallback được nghiệp vụ chấp thuận.

**Dùng queue vô hạn.** Quá tải chuyển thành latency và memory growth. Giới hạn queue và có backpressure.

**Chạy tác vụ tùy chọn chung executor với tác vụ quan trọng.** Một dependency chậm có thể ảnh hưởng chéo. Dùng bulkhead và giới hạn concurrency.

**Chuyển tác vụ sang nền nhưng không lưu bền vững.** Process restart làm mất công việc. Dùng outbox hoặc queue durable khi cần.

**Không quan sát fallback và circuit state.** Sự cố bị che giấu. Theo dõi số lần fallback, lag và thời gian suy giảm.

**Coi circuit breaker là cách phục hồi duy nhất.** Nó chỉ chặn lời gọi; hệ thống vẫn cần retry có kiểm soát, reconciliation, fallback hoặc quy trình tiếp tục.

## 16. Checklist review

- Dependency có owner và port rõ ràng không?
- Đã phân biệt dependency bắt buộc và tùy chọn chưa?
- Có xác định invariant nào không được bỏ qua khi dependency lỗi không?
- Deadline đầu-cuối có được truyền và tôn trọng không?
- Timeout của từng tầng có chừa thời gian cho xử lý nội bộ không?
- Retry có giới hạn, backoff, jitter và idempotency không?
- Có retry lặp ở nhiều tầng không?
- Circuit breaker có phân loại lỗi đúng không?
- Bulkhead có bảo vệ tài nguyên của dependency quan trọng không?
- Queue có giới hạn và backpressure không?
- Fallback có được nghiệp vụ chấp thuận và có TTL/version không?
- Tác vụ bất đồng bộ có outbox, retry và dead-letter phù hợp không?
- Kết quả unknown có quy trình đối soát không?
- Metrics, logs và traces có cho thấy tác động đến người dùng không?
- Tests bao phủ timeout, lỗi, phục hồi và suy giảm tải không?

## Kết luận

Một dependency chậm hoặc gián đoạn chỉ nên ảnh hưởng đến phạm vi chức năng thực sự cần nó. Muốn đạt điều đó, consumer cần một port có semantics rõ, timeout và deadline hữu hạn, retry có giới hạn, idempotency cho side effect, cùng cơ chế cô lập tài nguyên. Circuit breaker, bulkhead, fallback và xử lý bất đồng bộ là các công cụ có mục đích khác nhau; chọn chúng theo invariant và mức quan trọng của dependency. Kiểm thử failure và theo dõi runtime giúp xác minh hệ thống có thể suy giảm có kiểm soát, phục hồi an toàn và giữ hợp đồng cộng tác ổn định khi implementation bên ngoài gặp sự cố.
