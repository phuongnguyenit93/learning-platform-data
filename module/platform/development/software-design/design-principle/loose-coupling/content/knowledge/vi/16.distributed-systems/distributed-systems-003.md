# Liên kết do chuỗi gọi đồng bộ dài và yêu cầu độ trễ

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Hệ thống phân tán**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này phân tích cách một chuỗi gọi đồng bộ dài tạo liên kết về thời gian, khả năng sẵn sàng và độ trễ; đồng thời trình bày cách xác định ngân sách latency và chọn cơ chế cộng tác phù hợp.

## 1. Chuỗi gọi đồng bộ dài là gì?

Trong hệ thống phân tán, một yêu cầu thường đi qua nhiều service trước khi trả kết quả cho người dùng. Ví dụ, khi khách hàng xác nhận đơn hàng, API có thể gọi dịch vụ hồ sơ, định giá, tồn kho, thanh toán và vận chuyển. Nếu mỗi bước gọi service tiếp theo theo kiểu đồng bộ và chờ phản hồi, các bước tạo thành một chuỗi gọi trên đường xử lý của request.

```mermaid
flowchart LR
    U[Client] --> A[Order API]
    A --> B[Customer Service]
    B --> C[Pricing Service]
    C --> D[Inventory Service]
    D --> E[Payment Service]
    E --> F[Shipping Service]
    F --> U
```

Trong mô hình này, caller chỉ hoàn tất khi các lời gọi bắt buộc đã trả kết quả. Mỗi service có thể được triển khai độc lập, nhưng luồng nghiệp vụ vẫn phụ thuộc vào thời gian phản hồi và khả năng hoạt động của toàn bộ các service nằm trên đường gọi.

Một chuỗi dài làm tăng hai dạng ràng buộc:

- **Liên kết thời gian (temporal coupling):** thành phần phía trước phải chờ thành phần phía sau hoàn tất hoặc hết timeout.
- **Liên kết khả dụng (availability coupling):** nếu một dependency bắt buộc không đáp ứng, request đầu cuối có thể thất bại dù các thành phần còn lại vẫn khỏe.

Vì vậy, độc lập triển khai không tự động đồng nghĩa với độc lập vận hành. Hợp đồng gọi đồng bộ còn bao gồm latency, timeout, lỗi, retry và khả năng phục vụ tại thời điểm gọi.

## 2. Vì sao độ trễ cộng dồn trên đường gọi?

Khi các lời gọi được thực hiện tuần tự, thời gian chờ của từng bước thường cộng vào thời gian hoàn tất tổng thể. Với chuỗi gồm \(n\) dependency, có thể ước lượng:

\[
T_{total} = T_{local} + \sum_{i=1}^{n}(T_{network,i} + T_{service,i})
\]

Trong đó:

- \(T_{local}\) là thời gian xử lý của service đang điều phối.
- \(T_{network,i}\) là thời gian truyền và chờ mạng đến dependency thứ \(i\).
- \(T_{service,i}\) là thời gian dependency đó xử lý và tạo phản hồi.

Giả sử một API có bốn lời gọi tuần tự, mỗi bước trung bình mất 80 ms xử lý và 20 ms mạng. Riêng phần chờ bốn dependency đã khoảng 400 ms; thời gian xử lý local, serialization, queueing và các bước khác còn làm tổng latency cao hơn.

Đây chỉ là phép cộng cho một đường gọi tuần tự. Thực tế còn có queueing, contention, garbage collection, retry, connection pool và biến động tải. Vì vậy, không nên chỉ đo thời gian xử lý trung bình của từng service rồi cộng lại để dự đoán chính xác p95 hoặc p99 của toàn luồng.

## 3. Đường găng (critical path) quyết định thời gian phản hồi

Một request có thể gọi nhiều dependency theo các nhánh tuần tự và song song. Đường găng là chuỗi công việc dài nhất cần hoàn tất trước khi response có thể được trả.

```mermaid
flowchart TD
    A[Order API] --> B[Validate order]
    B --> C[Load customer]
    B --> D[Check inventory]
    C --> E[Calculate final price]
    D --> E
    E --> F[Authorize payment]
    F --> G[Return response]
```

Ở ví dụ này, tải hồ sơ và kiểm tra tồn kho có thể chạy song song nếu chúng độc lập. Nhưng bước tính giá cần cả hai kết quả, nên đường găng đi qua nhánh nào hoàn tất chậm hơn. Thanh toán vẫn là bước tuần tự sau tính giá.

Với hai tác vụ độc lập chạy song song, thời gian chờ lý tưởng gần với thời gian của tác vụ chậm hơn:

\[
T_{parallel} \approx \max(T_A, T_B) + T_{join}
\]

Điều này có thể giảm latency so với \(T_A + T_B\), nhưng chỉ khi hai tác vụ thực sự độc lập, tài nguyên đủ để chạy đồng thời và hệ thống có thể tổng hợp kết quả an toàn. Gọi song song quá nhiều dependency có thể làm tăng tải đột biến và queueing ở downstream.

## 4. Latency trung bình không mô tả đầy đủ trải nghiệm

Thời gian phản hồi có phân phối, không phải một con số cố định. Một service có thể trả lời phần lớn request trong 30 ms nhưng đôi khi mất 2 giây do queueing, cache miss, lock contention hoặc downstream chậm.

Các percentile thường dùng:

- **p50:** một nửa request hoàn tất nhanh hơn hoặc bằng giá trị này.
- **p95:** 95% request hoàn tất nhanh hơn hoặc bằng giá trị này.
- **p99:** 99% request hoàn tất nhanh hơn hoặc bằng giá trị này.

Trong chuỗi nhiều dependency, tail latency của từng thành phần có thể làm tail latency đầu cuối xấu đi. Nếu response cần tất cả các dependency, chỉ một dependency chậm ở một request cụ thể cũng có thể kéo dài toàn bộ request.

Ví dụ, nếu năm dependency độc lập đều có 99% request nhanh hơn ngưỡng riêng, xác suất tất cả cùng nằm trong 99% đó là xấp xỉ (0.99^5 \approx 95.1\%\). Đây là minh họa đơn giản với giả định độc lập và cùng phân phối; nó cho thấy việc ghép nhiều dependency có thể làm tỷ lệ request đạt ngưỡng đầu cuối thấp hơn. Trong hệ thống thật, độ trễ giữa các service có thể tương quan do cùng chịu tải hoặc cùng phụ thuộc một hạ tầng.

Do đó, cần theo dõi p50, p95, p99 và phân phối latency của cả request đầu cuối lẫn từng hop. Một con số trung bình đẹp có thể che giấu những request chậm mà người dùng cảm nhận rõ.

## 5. Chuỗi gọi đồng bộ tạo liên kết khả dụng

Nếu một request chỉ thành công khi tất cả dependency bắt buộc cùng hoạt động, availability đầu cuối có thể thấp hơn availability của từng service.

Với các dependency nối tiếp, giả sử mỗi thành phần độc lập và phải hoạt động thì request mới thành công:

\[
A_{end-to-end} \approx \prod_{i=1}^{n} A_i
\]

Ví dụ ba dependency có availability lần lượt là 99.9%, 99.95% và 99.9% thì availability lý tưởng của chuỗi thấp hơn từng giá trị riêng. Công thức chỉ là mô hình gần đúng; thực tế cần tính thêm lỗi mạng, retry, cache, fallback, tương quan sự cố và các đường xử lý thay thế.

Điểm kiến trúc cần nhớ: khi caller bắt buộc chờ một dependency, caller bị ảnh hưởng bởi khả năng sẵn sàng của dependency đó. Nếu dependency chỉ cung cấp thông tin tùy chọn, việc biến nó thành một lời gọi đồng bộ bắt buộc có thể làm giảm khả năng phục vụ của cả luồng.

## 6. Latency budget và deadline

Latency budget là phần thời gian tối đa được phân bổ cho từng bước để toàn bộ request đáp ứng mục tiêu phản hồi. Nếu API có mục tiêu p95 dưới 500 ms, không thể để từng dependency tự dùng timeout 500 ms rồi kỳ vọng request đầu cuối vẫn dưới 500 ms.

Một cách phân bổ minh họa:

| Thành phần | Ngân sách |
| --- | ---: |
| Gateway và xử lý local | 70 ms |
| Customer lookup | 80 ms |
| Pricing | 90 ms |
| Inventory | 100 ms |
| Payment authorization | 120 ms |
| Dự phòng serialization/network | 40 ms |
| **Tổng** | **500 ms** |

Đây là ngân sách thiết kế ví dụ, không phải phân phối mặc định. Mỗi service cần đo latency thực tế và phân bổ theo critical path, mức độ quan trọng và khả năng tối ưu.

**Deadline** là thời điểm cuối cùng mà toàn bộ thao tác còn được phép tiếp tục. Khi deadline của request là 500 ms và đã dùng 350 ms, downstream chỉ còn khoảng 150 ms, trừ phần thời gian cần cho xử lý và trả response. Deadline propagation giúp các service phía sau biết request còn bao nhiêu thời gian.

Timeout và deadline liên quan nhưng khác nhau:

- Timeout giới hạn thời gian chờ cho một thao tác cụ thể.
- Deadline giới hạn thời điểm kết thúc cho cả luồng hoặc request.

Nếu mỗi hop đặt timeout độc lập mà không xét thời gian đã tiêu thụ, tổng thời gian chờ có thể vượt xa mục tiêu của caller.

## 7. Truyền deadline và cancellation xuyên service

Một request nên mang theo deadline hoặc thời gian còn lại (remaining budget). Mỗi service tính ngân sách còn lại trước khi gọi dependency tiếp theo và không tạo timeout dài hơn deadline tổng.

Ví dụ TypeScript minh họa việc tính thời gian còn lại:

```ts
class DeadlineExceededError extends Error {}

function remainingMs(deadlineAt: number, now = Date.now()): number {
  const remaining = deadlineAt - now;
  if (remaining <= 0) {
    throw new DeadlineExceededError("Request deadline exceeded");
  }
  return remaining;
}

async function callWithBudget<T>(
  deadlineAt: number,
  operation: (signal: AbortSignal) => Promise<T>,
): Promise<T> {
  const budget = remainingMs(deadlineAt);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), budget);

  try {
    return await operation(controller.signal);
  } finally {
    clearTimeout(timer);
  }
}
```

Ví dụ này minh họa việc tạo timeout cục bộ từ deadline còn lại. Trong production, cần dùng clock phù hợp, xử lý `AbortError`, bảo đảm HTTP/database client thực sự tôn trọng `AbortSignal`, và tránh để timer cục bộ gia hạn deadline tổng. Với giao tiếp liên tiến trình, deadline cần được truyền qua metadata/header theo một định dạng được thống nhất.

Cancellation quan trọng vì caller có thể đã hết thời gian hoặc người dùng đã hủy thao tác. Nếu service tiếp tục thực hiện công việc đắt tiền sau khi caller không còn cần kết quả, hệ thống tiêu tốn tài nguyên và có thể tạo tác dụng phụ không mong muốn. Tuy nhiên, hủy request không tự động hoàn tác một tác dụng phụ đã commit; nghiệp vụ cần semantics riêng cho cancellation và compensation.

## 8. Vì sao timeout dài có thể làm sự cố lan rộng?

Khi một downstream chậm, các request phía trước giữ connection, thread, coroutine, memory hoặc slot trong connection pool lâu hơn. Nếu tải tiếp tục đến, số request đang chờ tăng lên. Điều này có thể làm cạn tài nguyên và khiến các service khác cũng chậm theo.

Một chuỗi sự cố thường diễn ra như sau:

1. Service B xử lý chậm do database hoặc queue quá tải.
2. Service A gọi B đồng bộ và giữ request đang mở.
3. Số request đồng thời ở A tăng lên, chiếm connection và worker.
4. A bắt đầu chậm với cả request không cần B.
5. Gateway hoặc client timeout và retry, tạo thêm tải.
6. Sự cố lan sang các thành phần khác trong chuỗi.

Timeout quá dài giữ tài nguyên lâu; timeout quá ngắn có thể hủy những thao tác hợp lệ. Cần chọn timeout dựa trên latency budget, phân phối thực tế và semantics của thao tác. Timeout nên có chủ đích ở mỗi ranh giới, không dùng một giá trị tùy tiện cho toàn hệ thống.

## 9. Retry có thể khuếch đại tải

Retry hữu ích khi lỗi có tính tạm thời, nhưng retry đồng bộ có thể làm tăng số lần gọi trên downstream đang gặp sự cố. Nếu nhiều tầng cùng retry, một request ban đầu có thể tạo ra nhiều lần thử ở mỗi tầng.

Ví dụ, gateway thử tối đa 3 lần, service A thử 3 lần và service B cũng thử 3 lần. Trong trường hợp xấu nhất, một thao tác logic có thể tạo tới \(3 \times 3 \times 3 = 27\) lần gọi ở tầng sâu, tùy cách retry được lồng nhau.

Các nguyên tắc cần áp dụng:

- Chỉ retry lỗi được phân loại là tạm thời và thao tác có semantics an toàn khi lặp.
- Đặt giới hạn số lần thử và deadline tổng.
- Dùng exponential backoff và jitter khi phù hợp.
- Tránh retry đồng thời ở mọi tầng mà không có ngân sách chung.
- Dùng idempotency key cho các thao tác tạo tác dụng phụ khi provider hỗ trợ.
- Theo dõi retry rate và số lần thử trên mỗi request.

Không retry lỗi validation, authorization hoặc trạng thái nghiệp vụ không hợp lệ như thể đó là lỗi mạng. Với timeout sau khi gửi lệnh thanh toán, kết quả có thể chưa rõ; cần idempotency hoặc đối soát trước khi gửi lại.

## 10. Circuit breaker và bulkhead

Hai mẫu thiết kế thường dùng để giới hạn tác động của dependency chậm hoặc lỗi:

**Circuit breaker** theo dõi lỗi hoặc timeout của dependency. Khi vượt ngưỡng, nó chuyển sang trạng thái open và từ chối lời gọi trong một khoảng thời gian, thay vì tiếp tục gửi request chắc chắn thất bại. Sau đó, trạng thái half-open cho phép một số probe để kiểm tra dependency đã phục hồi chưa.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: failure threshold reached
    Open --> HalfOpen: reset timeout elapsed
    HalfOpen --> Closed: probe succeeds
    HalfOpen --> Open: probe fails
```

**Bulkhead** giới hạn tài nguyên dành cho từng dependency hoặc nhóm công việc. Ví dụ, số request đồng thời đến dịch vụ báo cáo được giới hạn riêng để nó không chiếm hết worker hoặc connection cần cho thanh toán.

Circuit breaker giảm lời gọi vào dependency đang lỗi; bulkhead ngăn một dependency chiếm hết tài nguyên của caller. Chúng không làm dependency nhanh hơn và cũng không thay thế timeout, deadline hoặc fallback. Cần chọn ngưỡng, cửa sổ đo và giới hạn tài nguyên dựa trên tải thực tế.

## 11. Khi nào nên gọi song song?

Nếu nhiều dependency không phụ thuộc kết quả của nhau, có thể gọi song song để giảm critical path. Ví dụ tải hồ sơ khách hàng và thông tin vận chuyển có thể chạy đồng thời nếu mỗi thao tác độc lập.

```ts
const [customer, shippingOptions] = await Promise.all([
  customerClient.get(customerId, { signal }),
  shippingClient.optionsFor(address, { signal }),
]);

return buildCheckoutView(customer, shippingOptions);
```

`Promise.all` trả kết quả khi tất cả Promise hoàn tất và reject khi một Promise reject. Các lời gọi đã bắt đầu không tự động bị hủy khi một nhánh lỗi; nếu cần dừng các nhánh còn lại, phải dùng cancellation signal và đảm bảo client hỗ trợ.

Gọi song song chỉ hợp lệ khi:

- Các thao tác không cần kết quả của nhau để bắt đầu.
- Thứ tự tác dụng phụ không phải một phần yêu cầu nghiệp vụ.
- Hệ thống chịu được mức concurrency tăng thêm.
- Có chính sách xử lý lỗi từng nhánh và deadline chung.

Không nên song song hóa các bước có phụ thuộc dữ liệu hoặc cần thứ tự commit. Ví dụ không thể authorize payment trước khi biết tổng tiền chính xác nếu tổng tiền phụ thuộc vào kết quả định giá.

## 12. Fan-out/fan-in và chi phí tổng hợp

Fan-out là một service phát nhiều lời gọi đến các dependency hoặc partition; fan-in là bước tổng hợp kết quả. Mô hình này có thể giảm thời gian chờ nếu nhánh độc lập, nhưng latency tổng thường phụ thuộc nhánh chậm nhất và việc tổng hợp.

Các rủi ro:

- Một nhánh chậm làm toàn bộ fan-in phải chờ.
- Một nhánh lỗi có thể làm thất bại cả request nếu kết quả là bắt buộc.
- Số lượng lời gọi tăng theo kích thước fan-out, gây áp lực lên downstream.
- Kết quả có thể không đồng nhất về thời điểm nếu dữ liệu được đọc từ nhiều nguồn.
- Retry từng nhánh có thể tạo tải lớn nếu không có budget.

Hãy đặt giới hạn concurrency, deadline từng nhánh, timeout tổng và quy tắc partial result. Nếu một nhánh là tùy chọn, có thể trả kết quả suy giảm (degraded response) với thông tin rõ ràng thay vì làm toàn bộ request thất bại.

## 13. Chuyển một phần công việc sang xử lý bất đồng bộ

Không phải mọi công việc cần hoàn tất trước khi trả response cho người dùng. Nếu một bước không ảnh hưởng đến quyết định tức thời, có thể gửi command hoặc event để xử lý sau.

Ví dụ sau khi đơn hàng được tạo thành công:

- Gửi email xác nhận.
- Cập nhật chỉ mục tìm kiếm.
- Gửi dữ liệu phân tích.
- Đồng bộ dữ liệu sang hệ thống báo cáo.

Các công việc này thường không cần nằm trên critical path của response tạo đơn. Có thể phát event `OrderCreated` sau khi thay đổi nghiệp vụ được commit, rồi các consumer xử lý độc lập.

```mermaid
flowchart TD
    A[Checkout API] --> B[Create order transaction]
    B --> C[(Order DB + Outbox)]
    C --> D[Outbox publisher]
    D --> E[(Message broker)]
    E --> F[Email consumer]
    E --> G[Search index consumer]
    E --> H[Analytics consumer]
    B --> I[Return order confirmation]
```

Response có thể được trả sau khi đơn hàng được commit; email, indexing và analytics tiếp tục sau đó. Outbox giúp lưu thay đổi đơn hàng và thông điệp cần phát trong cùng transaction cục bộ, tránh khoảng trống giữa commit database và gửi message. Consumer vẫn cần xử lý duplicate và lỗi theo hợp đồng.

## 14. Đồng bộ và bất đồng bộ là lựa chọn về semantics

Chuyển một lời gọi sang queue không đơn giản là tối ưu tốc độ. Nó thay đổi cách caller quan sát kết quả và cách hệ thống xử lý lỗi.

| Khía cạnh | Gọi đồng bộ | Gửi command/event bất đồng bộ |
| --- | --- | --- |
| Kết quả | Có thể trả trực tiếp trong cùng request | Thường trả accepted hoặc command ID |
| Thời điểm hoàn tất | Caller chờ dependency | Consumer xử lý sau |
| Lỗi | Có thể trả lỗi ngay cho caller | Lỗi xuất hiện sau, cần status, retry và dead-letter |
| Nhất quán | Có thể đọc kết quả ngay sau khi thao tác hoàn tất | Có thể eventual consistency |
| Coupling thời gian | Caller phụ thuộc thời gian phản hồi | Producer ít phụ thuộc thời điểm consumer xử lý |
| Vận hành | Ít thành phần trung gian hơn | Cần broker, consumer, quan sát queue và xử lý duplicate |

Chọn bất đồng bộ khi nghiệp vụ cho phép trì hoãn kết quả, có thể biểu diễn trạng thái chờ và có cách xử lý lỗi sau đó. Giữ đồng bộ khi caller cần kết quả để quyết định bước tiếp theo ngay lập tức, chẳng hạn xác minh hạn mức trước khi chấp nhận giao dịch.

## 15. Eventual consistency và trải nghiệm người dùng

Khi chuyển một phần công việc sang bất đồng bộ, dữ liệu ở các hệ thống có thể không cập nhật đồng thời. Ví dụ đơn hàng đã được tạo nhưng chỉ mục tìm kiếm chưa có bản ghi mới; email xác nhận chưa được gửi; màn hình quản trị có thể hiển thị trạng thái đang xử lý.

Để xử lý tốt, cần:

- Xác định nguồn dữ liệu chuẩn (source of truth).
- Công bố trạng thái trung gian như `pending`, `processing`, `completed` hoặc `failed`.
- Cho phép tra cứu trạng thái hoặc nhận thông báo khi hoàn tất.
- Thiết kế consumer idempotent và có retry giới hạn.
- Xác định SLA hoặc thời gian kỳ vọng cho tác vụ bất đồng bộ.
- Cung cấp quy trình phục hồi, retry thủ công hoặc đối soát khi bị kẹt.

Không nên chuyển một quy tắc quyết định quan trọng sang bất đồng bộ nếu caller cần biết kết quả trước khi cam kết giao dịch. Ví dụ, nếu đơn hàng chỉ được xác nhận khi tồn kho đã được giữ thành công, việc chỉ enqueue lệnh giữ hàng rồi trả `confirmed` có thể tạo cam kết sai. Có thể trả `pending` và hoàn tất sau, hoặc giữ bước kiểm tra/giữ hàng đồng bộ tùy yêu cầu nghiệp vụ.

## 16. Saga cho quy trình nhiều bước

Một quy trình phân tán dài có thể gồm nhiều thao tác thay đổi trạng thái ở nhiều service: tạo đơn, giữ hàng, authorize payment và đặt vận chuyển. Giữ tất cả trong một chuỗi gọi đồng bộ có thể tạo latency cao và liên kết khả dụng mạnh.

Saga chia quy trình thành các bước có trạng thái và hành động bù trừ. Mỗi bước commit cục bộ; nếu bước sau thất bại, workflow thực hiện compensation đã định nghĩa thay vì rollback một transaction phân tán duy nhất.

Ví dụ:

```mermaid
flowchart TD
    A[Create order: Pending] --> B[Reserve inventory]
    B --> C[Authorize payment]
    C --> D[Arrange shipment]
    D --> E[Confirm order]
    B -->|failure| X[Reject order]
    C -->|failure| Y[Release inventory]
    Y --> X
    D -->|failure| Z[Void payment]
    Z --> Y
```

Saga có thể được điều phối (orchestration) bởi một workflow owner hoặc phối hợp qua events (choreography). Cả hai cách đều cần định nghĩa timeout, retry, idempotency, trạng thái và compensation. Compensation là hành động nghiệp vụ mới, không phải rollback vật lý mọi thứ đã xảy ra; ví dụ hoàn tiền có thể không xóa được lịch sử giao dịch.

Saga giảm nhu cầu giữ một request đồng bộ mở trong toàn bộ quy trình, nhưng tăng độ phức tạp vận hành và khả năng quan sát. Chỉ áp dụng khi quy trình thực sự cần nhiều bước độc lập và nghiệp vụ chấp nhận trạng thái trung gian.

## 17. Caching và dữ liệu đọc có thể tái sử dụng

Nếu một dependency được gọi thường xuyên để lấy dữ liệu ít thay đổi, cache có thể giảm số lần gọi và latency. Tuy nhiên, cache tạo thêm bản sao dữ liệu và cần chính sách nhất quán.

Hãy xác định:

- TTL hoặc điều kiện invalidation.
- Dữ liệu nào được cache và dữ liệu nào cần đọc mới.
- Hành vi khi cache miss hoặc cache unavailable.
- Có cho phép trả dữ liệu stale trong thời gian ngắn không.
- Key có phân tách theo tenant/user/permission không.
- Cache được chia sẻ giữa các instance hay chỉ nằm trong process.

Cache phù hợp cho dữ liệu đọc có thể chấp nhận freshness theo một hợp đồng rõ. Không nên cache một quyết định cần trạng thái tức thời như hạn mức còn lại hoặc quyền truy cập đã bị thu hồi nếu nghiệp vụ không cho phép dữ liệu cũ.

Một lựa chọn khác là read model được cập nhật bất đồng bộ. Nó giảm chuỗi truy vấn đồng bộ nhưng có eventual consistency; caller cần biết dữ liệu phản ánh thời điểm nào.

## 18. Fallback và degraded mode

Khi dependency tùy chọn không sẵn sàng, service có thể tiếp tục cung cấp một phần chức năng với dữ liệu thay thế hoặc bỏ qua một phần thông tin. Đây là degraded mode.

Ví dụ, trang sản phẩm có thể hiển thị thông tin cơ bản dù dịch vụ gợi ý sản phẩm tạm thời lỗi. Nhưng hệ thống không nên giả vờ thanh toán thành công nếu payment provider không phản hồi.

Fallback cần có quy tắc:

- Chỉ dùng cho dữ liệu hoặc chức năng được phép thiếu.
- Nêu rõ nguồn và mức độ cũ của dữ liệu nếu trả cache stale.
- Không biến lỗi an toàn hoặc quyền truy cập thành kết quả cho phép.
- Có metric để biết fallback đang được dùng và kéo dài bao lâu.
- Tránh fallback tạo kết quả sai nghiệp vụ hoặc che giấu lỗi kéo dài.

Không nên dùng default value tùy tiện để làm request luôn thành công. Fallback là một phần hợp đồng và phải được kiểm thử như một đường xử lý riêng.

## 19. Khi nào nên giữ lời gọi đồng bộ?

Không phải mọi chuỗi gọi đều cần chuyển sang bất đồng bộ. Gọi đồng bộ thường phù hợp khi:

- Caller cần kết quả để quyết định ngay trong cùng tương tác.
- Số dependency ít, latency ổn định và nằm trong ngân sách.
- Thao tác ngắn và có giới hạn tài nguyên rõ.
- Việc trì hoãn sẽ làm thay đổi semantics nghiệp vụ hoặc gây trải nghiệm khó hiểu.
- Có thể áp dụng timeout, deadline, circuit breaker và fallback phù hợp.

Ví dụ, kiểm tra quyền trước khi trả dữ liệu nhạy cảm cần được thực hiện trước khi response được gửi. Việc chuyển kiểm tra quyền sang event xử lý sau sẽ làm sai ranh giới bảo mật.

Hãy ưu tiên giảm số hop không cần thiết, đặt dữ liệu cùng nơi sở hữu hợp lý, gom thao tác đọc có liên quan và tối ưu critical path trước khi thêm broker hoặc workflow engine. Bất đồng bộ có chi phí về trạng thái, quan sát và xử lý lỗi; chỉ nên dùng khi lợi ích về thời gian hoặc khả năng chịu lỗi đáng kể.

## 20. Đo lường và quan sát chuỗi gọi

Muốn cải thiện latency, cần biết thời gian đang tiêu thụ ở đâu. Các kỹ thuật thường dùng:

- **Distributed tracing:** gắn trace ID/span ID để theo dõi một request qua nhiều service.
- **Metrics:** đo request rate, error rate, duration histogram, p95/p99, timeout, retry và queue depth.
- **Structured logs:** ghi correlation ID, dependency, outcome và thời gian xử lý mà không lộ dữ liệu nhạy cảm.
- **Service map:** hiển thị các dependency và số lần gọi giữa service.
- **Critical path analysis:** tìm hop hoặc nhánh đang quyết định latency đầu cuối.

Một trace có thể cho thấy API mất 900 ms, trong đó Customer mất 40 ms, Pricing mất 70 ms, Inventory mất 600 ms và Payment mất 100 ms. Tối ưu Inventory hoặc thay đổi cách gọi Inventory có thể đem lại hiệu quả lớn hơn tối ưu các bước vốn chỉ chiếm vài chục millisecond.

Khi đo, cần phân biệt thời gian service xử lý với thời gian chờ queue, network, connection pool và retry. Một span dài không nhất thiết toàn bộ thời gian được dùng cho CPU xử lý.

## 21. Kiểm thử latency và lỗi ở ranh giới

Unit test xác minh logic điều phối với fake nhanh và xác định, nhưng không chứng minh latency của network hoặc database thật. Cần kết hợp các tầng:

| Tầng | Mục tiêu | Cách kiểm tra |
| --- | --- | --- |
| Unit test | Logic xử lý kết quả, timeout và fallback | Fake dependency, fake clock |
| Contract test | Semantics timeout, lỗi và payload giữa caller/provider | Bộ test chung cho adapter hoặc schema |
| Integration test | Timeout thật, connection pool, retry và serialization | Dependency test hoặc môi trường tương thích |
| Load test | Latency distribution và throughput dưới tải | Đo p50/p95/p99, saturation và error rate |
| Resilience test | Hành vi khi dependency chậm, lỗi hoặc mất kết nối | Fault injection có kiểm soát |

Các tình huống quan trọng:

- Dependency trả nhanh, chậm sát timeout và vượt deadline.
- Một nhánh fan-out thất bại trong khi nhánh khác đã hoàn tất.
- Retry xảy ra khi còn đủ ngân sách và bị dừng khi hết deadline.
- Circuit breaker mở và half-open theo ngưỡng.
- Caller hủy request và downstream dừng công việc nếu có thể.
- Queue tăng backlog và worker xử lý chậm.
- Consumer nhận message trùng và không tạo tác dụng phụ lặp.
- Fallback chỉ được dùng cho chức năng tùy chọn.

Không nên dùng một bài load test duy nhất để kết luận hệ thống ổn định trong mọi điều kiện. Hãy kiểm thử các mức tải, phân phối dữ liệu, tỷ lệ lỗi và kiểu burst phù hợp với thực tế vận hành.

## 22. Quy trình phân tích một chuỗi gọi dài

Khi một API có latency cao hoặc phụ thuộc nhiều service, có thể thực hiện theo trình tự:

1. **Vẽ call graph:** liệt kê các service được gọi và xác định lời gọi tuần tự, song song, tùy chọn hay bắt buộc.
2. **Đo critical path:** dùng trace để tìm hop chiếm nhiều thời gian và các điểm chờ queue/network.
3. **Xác định SLO:** ghi mục tiêu latency và percentile cần đáp ứng cho request đầu cuối.
4. **Phân bổ latency budget:** chia ngân sách cho local work và từng dependency trên critical path.
5. **Thiết lập deadline/timeout:** truyền thời gian còn lại, không để mỗi hop tự tiêu thụ ngân sách không giới hạn.
6. **Đánh giá coupling:** dependency nào bắt buộc đồng bộ, dependency nào có thể chuyển thành command/event hoặc read model.
7. **Giảm số hop:** loại bỏ lời gọi trùng, gom dữ liệu phù hợp hoặc đặt logic gần nơi sở hữu dữ liệu.
8. **Bảo vệ tài nguyên:** áp dụng bulkhead, circuit breaker, retry budget và cancellation.
9. **Đánh giá consistency:** nếu chuyển bất đồng bộ, xác định trạng thái trung gian, source of truth và compensation.
10. **Kiểm thử và quan sát:** chạy contract, integration, load và resilience tests; theo dõi latency và lỗi sau thay đổi.

Mỗi thay đổi nên có giả thuyết đo được, ví dụ giảm một hop bắt buộc khỏi critical path hoặc giới hạn thời gian chờ Payment ở 120 ms. Sau triển khai, dùng trace và metrics để xác nhận tác động thực tế.

## 23. Những sai lầm thường gặp

**Cộng các latency trung bình rồi xem đó là p95 đầu cuối:** percentile không cộng tuyến tính như số trung bình. Hãy đo phân phối của cả request và từng hop.

**Đặt timeout giống nhau ở mọi tầng:** timeout mỗi hop có thể vượt deadline tổng. Truyền deadline và phân bổ budget theo critical path.

**Retry ở nhiều tầng:** số lần gọi có thể nhân lên và làm downstream quá tải hơn. Chọn nơi retry có thẩm quyền và đặt budget chung.

**Chuyển tất cả sang bất đồng bộ:** kết quả chậm hơn, trạng thái phức tạp hơn và có eventual consistency. Chỉ tách những công việc không cần kết quả tức thời.

**Gọi song song mọi dependency:** fan-out lớn có thể làm tăng tải, gây saturation và tạo tail latency do nhánh chậm nhất. Giới hạn concurrency và xác định nhánh bắt buộc.

**Coi circuit breaker là giải pháp latency:** breaker ngăn gọi khi dependency lỗi, nhưng không làm request thành công nếu không có fallback phù hợp.

**Dùng cache cho dữ liệu cần chính xác tức thời:** dữ liệu stale có thể gây quyết định sai. Quy định freshness và nguồn dữ liệu chuẩn.

**Bỏ qua tác dụng phụ khi hủy:** client timeout không có nghĩa server chưa thực hiện thao tác. Dùng idempotency và reconciliation cho kết quả không rõ.

**Đánh giá service riêng lẻ:** service có p95 tốt vẫn có thể nằm trong một chuỗi có p99 xấu. Theo dõi end-to-end và critical path.

## 24. Checklist tự đánh giá

Khi review một luồng gọi phân tán, hãy xác nhận:

- [ ] Đã vẽ call graph và phân biệt lời gọi tuần tự với song song.
- [ ] Đã xác định dependency bắt buộc và dependency tùy chọn.
- [ ] Đã đo latency đầu cuối và latency từng hop bằng tracing.
- [ ] SLO sử dụng percentile phù hợp, không chỉ thời gian trung bình.
- [ ] Latency budget được phân bổ theo critical path.
- [ ] Deadline được truyền hoặc ngân sách còn lại được tính ở mỗi hop.
- [ ] Timeout không làm tổng thời gian vượt mục tiêu đầu cuối.
- [ ] Retry có giới hạn, backoff, jitter và idempotency phù hợp.
- [ ] Circuit breaker và bulkhead được cấu hình theo tải và rủi ro thực tế.
- [ ] Fan-out có giới hạn concurrency và quy tắc partial result.
- [ ] Công việc bất đồng bộ có trạng thái, retry, dead-letter và cách tra cứu kết quả.
- [ ] Event chỉ được phát khi sự kiện nghiệp vụ thực sự xảy ra.
- [ ] Eventual consistency và compensation được chấp nhận bởi nghiệp vụ.
- [ ] Cache có freshness, invalidation và tenant isolation rõ ràng.
- [ ] Unit, contract, integration, load và resilience tests bao phủ rủi ro phù hợp.

## 25. Kết luận

Chuỗi gọi đồng bộ dài làm latency cộng dồn trên critical path và khiến caller phụ thuộc vào thời gian phản hồi, khả năng sẵn sàng cùng hành vi lỗi của nhiều dependency. Việc tách service về mặt triển khai không loại bỏ liên kết thời gian trong một request. Latency budget, deadline propagation, timeout, retry budget, circuit breaker và bulkhead giúp giới hạn tác động của các dependency.

Khi một công việc không cần kết quả ngay, command, event, queue hoặc workflow bất đồng bộ có thể đưa nó ra khỏi critical path. Đổi lại, hệ thống phải quản lý trạng thái trung gian, idempotency, eventual consistency và phục hồi. Quyết định tốt dựa trên semantics nghiệp vụ, số liệu tracing, SLO và kiểm thử ở đúng ranh giới; mục tiêu là giữ những lời gọi đồng bộ thực sự cần thiết ngắn, có giới hạn và có hợp đồng rõ ràng.
