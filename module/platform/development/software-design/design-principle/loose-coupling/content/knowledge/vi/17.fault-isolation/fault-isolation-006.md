# Sử dụng circuit breaker và bulkhead cho phạm vi lỗi phù hợp

## Mục tiêu

Trong hệ thống phân tán, một dịch vụ có thể phụ thuộc vào nhiều dịch vụ hoặc tài nguyên bên ngoài. Khi một dependency phản hồi chậm, lỗi liên tục hoặc cạn tài nguyên, sự cố có thể lan sang thành phần gọi nó. Các request chờ quá lâu giữ thread, connection và bộ nhớ; hàng đợi tăng; những chức năng vốn khỏe mạnh cũng có thể ngừng phục vụ.

Circuit breaker và bulkhead là hai cơ chế cô lập lỗi thường được dùng cùng nhau, nhưng chúng giải quyết hai vấn đề khác nhau:

- **Circuit breaker** ngừng gửi lời gọi mới đến một dependency đang có dấu hiệu không khỏe trong một khoảng thời gian, rồi cho phép thăm dò có kiểm soát để phục hồi.
- **Bulkhead** giới hạn tài nguyên mà một nhóm công việc hoặc dependency có thể sử dụng, để một nhóm bị chậm không chiếm hết năng lực của các nhóm khác.

Chọn đúng phạm vi rất quan trọng. Một circuit breaker đặt quá rộng có thể chặn cả những thao tác vẫn khỏe mạnh. Một bulkhead dùng chung cho mọi dependency có thể không ngăn được sự cố lan truyền. Ngược lại, tạo quá nhiều breaker hoặc pool nhỏ có thể tăng độ phức tạp, gây từ chối request không cần thiết và khó vận hành.

Bài học này giúp bạn xác định ranh giới lỗi, lựa chọn phạm vi breaker và bulkhead, cấu hình ngưỡng phù hợp, thiết kế fallback, kết hợp timeout và retry, đồng thời kiểm thử khả năng cô lập.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa circuit breaker và bulkhead.
- Nhận diện cách lỗi chậm, lỗi liên tục và cạn tài nguyên lan truyền giữa các thành phần.
- Chọn phạm vi cô lập theo dependency, thao tác, tenant hoặc nhóm tài nguyên.
- Hiểu các trạng thái của circuit breaker và cách chọn ngưỡng chuyển trạng thái.
- Thiết kế bulkhead bằng giới hạn concurrency, pool và hàng đợi có giới hạn.
- Kết hợp timeout, retry, fallback và giới hạn tải mà không khuếch đại lỗi.
- Kiểm thử chuyển trạng thái, phục hồi và sự độc lập giữa các nhóm request.

## 1. Vì sao cần cô lập lỗi?

Giả sử dịch vụ Checkout gọi đồng bộ ba dependency: Pricing, Inventory và Payment. Inventory bắt đầu phản hồi chậm. Các request checkout giữ thread trong khi chờ Inventory. Thread pool của Checkout dần cạn; request đọc lịch sử đơn hàng cũng không còn thread để xử lý, dù chức năng này không cần Inventory.

Một sự cố ở một dependency đã ảnh hưởng đến chức năng khác thông qua tài nguyên dùng chung.

~~~mermaid
flowchart LR
    U[Client requests] --> C[Checkout service]
    C --> I[Inventory service]
    C --> P[Payment service]
    C --> O[Order query]
    I -->|slow responses| C
    C -->|threads occupied| X[Shared worker pool exhausted]
    X --> O
~~~

Cần phân biệt các dạng lỗi:

- **Lỗi nhanh:** dependency trả lỗi ngay, ví dụ từ chối hoặc HTTP 5xx.
- **Lỗi chậm:** dependency không trả lời trong thời gian dự kiến, khiến caller giữ tài nguyên.
- **Mất kết nối:** DNS, socket, TLS hoặc network path gặp lỗi.
- **Cạn tài nguyên:** connection pool, thread, queue hoặc giới hạn dịch vụ bị sử dụng hết.
- **Lỗi một phần:** một số request hoặc thao tác lỗi trong khi phần còn lại vẫn hoạt động.

Circuit breaker và bulkhead bổ sung cho nhau. Breaker hạn chế lời gọi đến dependency có vấn đề; bulkhead giới hạn lượng công việc có thể bị ảnh hưởng cùng lúc. Cả hai đều cần timeout và chính sách xử lý lỗi rõ ràng.

## 2. Circuit breaker ngăn lời gọi lặp vào dependency không khỏe

Circuit breaker theo dõi kết quả lời gọi đến một dependency hoặc một nhóm thao tác. Khi tỷ lệ lỗi hoặc độ trễ vượt ngưỡng trong một cửa sổ quan sát, breaker mở và từ chối lời gọi mới trong một khoảng thời gian.

Mẫu này thường có ba trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: failure threshold reached
    Open --> HalfOpen: wait duration elapsed
    HalfOpen --> Closed: probe succeeds
    HalfOpen --> Open: probe fails
~~~

- **Closed:** lời gọi được chuyển đến dependency; breaker ghi nhận kết quả và độ trễ.
- **Open:** lời gọi mới bị chặn ngay, không tiếp tục làm dependency quá tải.
- **Half-open:** sau thời gian chờ, breaker cho phép một số ít lời gọi thăm dò để đánh giá khả năng phục hồi.

Nếu probe thành công theo chính sách, breaker trở về Closed. Nếu probe thất bại, breaker quay lại Open và bắt đầu một khoảng chờ mới.

Circuit breaker không sửa dependency và cũng không bảo đảm request thành công. Nó bảo vệ caller khỏi việc liên tục chờ một dependency đang không đáp ứng, đồng thời tạo cơ hội để dependency phục hồi.

## 3. Chọn tín hiệu và ngưỡng mở circuit breaker

Breaker cần phân biệt lỗi phản ánh sức khỏe dependency với kết quả nghiệp vụ bình thường.

Các tín hiệu thường dùng:

- Tỷ lệ lỗi trong một cửa sổ thời gian.
- Số lượng lỗi liên tiếp.
- Tỷ lệ lời gọi vượt ngưỡng độ trễ.
- Số lời gọi tối thiểu trước khi đánh giá tỷ lệ.
- Kết quả timeout hoặc lỗi kết nối.

Không phải mọi exception đều nên được tính là lỗi dependency. Ví dụ:

- Lỗi validation do dữ liệu đầu vào không hợp lệ thường không phản ánh sức khỏe của dịch vụ bên ngoài.
- HTTP 400 có thể là lỗi request từ caller.
- HTTP 429 có thể biểu thị rate limit; cần xử lý theo chính sách quota và retry-after.
- HTTP 5xx hoặc timeout thường là tín hiệu dependency có vấn đề.
- Một kết quả nghiệp vụ như không đủ tồn kho có thể là phản hồi thành công về mặt giao tiếp, dù use case không được chấp thuận.

Nếu breaker đếm cả lỗi nghiệp vụ, nó có thể mở dù dependency hoạt động bình thường. Nếu chỉ đếm exception nhưng bỏ qua timeout hoặc response chậm, breaker có thể không phát hiện vấn đề đang làm cạn tài nguyên caller.

Ví dụ cấu hình minh họa:

~~~yaml
circuitBreaker:
  failureRateThreshold: 50
  slowCallRateThreshold: 60
  slowCallDuration: 800ms
  minimumNumberOfCalls: 20
  slidingWindow: 30s
  openStateDuration: 10s
  halfOpenPermittedCalls: 3
~~~

Các con số chỉ minh họa, không phải mặc định áp dụng cho mọi hệ thống. Cần chọn dựa trên latency bình thường, lưu lượng, SLO, mức độ nghiêm trọng của thao tác và khả năng phục hồi của dependency.

### 3.1. Cửa sổ quan sát và số mẫu tối thiểu

Nếu lưu lượng thấp, chỉ một lỗi có thể tạo tỷ lệ lỗi 100%. Breaker cần số mẫu tối thiểu trước khi đánh giá tỷ lệ, hoặc dùng chính sách lỗi liên tiếp phù hợp.

Cửa sổ quá ngắn có thể phản ứng với dao động nhất thời. Cửa sổ quá dài có thể phát hiện sự cố chậm. Có thể dùng cửa sổ theo thời gian hoặc theo số lời gọi, tùy thư viện và đặc tính tải.

### 3.2. Lỗi nhanh và lời gọi chậm

Một dependency có thể không trả lỗi mà chỉ phản hồi chậm. Caller vẫn bị ảnh hưởng vì thread và connection bị giữ lâu. Theo dõi slow-call rate giúp breaker nhận diện tình huống này.

Ngưỡng slow-call phải phù hợp với timeout và SLO. Nếu timeout của caller là 1 giây, đặt ngưỡng slow-call là 5 giây sẽ không giúp caller bảo vệ tài nguyên kịp thời.

## 4. Chọn phạm vi circuit breaker phù hợp

Breaker có thể được đặt quanh một dependency, một endpoint hoặc một nhóm thao tác có cùng đặc tính lỗi. Phạm vi cần cân bằng giữa cô lập và khả năng quan sát đủ dữ liệu.

Ví dụ, một dịch vụ dùng hai API của cùng một nhà cung cấp:

- API tra cứu trạng thái có độ trễ thấp và lưu lượng lớn.
- API tạo giao dịch có độ trễ cao hơn, quota và tác dụng phụ riêng.

Nếu cả hai dùng chung một breaker, lỗi của API tạo giao dịch có thể mở breaker và chặn cả thao tác tra cứu vẫn hoạt động tốt. Có thể cần breaker riêng cho từng nhóm thao tác nếu đặc tính và tác động lỗi khác nhau.

Hãy xem xét:

1. Các thao tác có cùng endpoint hoặc cùng dependency failure domain không?
2. Chúng có cùng SLO, timeout và chính sách retry không?
3. Một thao tác lỗi có thể làm các thao tác khác bị chặn không?
4. Lưu lượng của từng nhóm có đủ để đánh giá sức khỏe độc lập không?
5. Breaker riêng có tạo quá nhiều trạng thái và khó vận hành không?

Không nên tạo breaker cho từng người dùng hoặc từng request key nếu số lượng có thể tăng không giới hạn. Điều đó tạo cardinality lớn, khó theo dõi và có thể làm mỗi breaker không đủ mẫu để đánh giá. Phạm vi thường phù hợp là dependency hoặc nhóm thao tác có chung failure mode.

### 4.1. Breaker thường có trạng thái cục bộ theo instance

Trong nhiều triển khai, mỗi instance của dịch vụ có breaker riêng. Khi một instance mở breaker, instance khác có thể vẫn ở trạng thái Closed và tiếp tục gọi dependency.

Điều này không nhất thiết là lỗi: mỗi instance tự bảo vệ tài nguyên của mình. Nhưng khi dependency đang gặp sự cố diện rộng, tổng số lời gọi từ nhiều instance vẫn có thể đáng kể. Cần kết hợp giới hạn concurrency, rate limiting, retry budget và cơ chế bảo vệ ở tầng dependency.

Không nên mặc định rằng một breaker cục bộ là công tắc toàn hệ thống. Nếu cần điều phối toàn cục, hãy cân nhắc độ trễ, tính nhất quán và nguy cơ tạo thêm một điểm lỗi trung tâm.

## 5. Bulkhead cô lập tài nguyên giữa các nhóm công việc

Bulkhead lấy ý tưởng từ các khoang kín trên tàu: một khoang bị ngập không làm toàn bộ tàu chìm. Trong phần mềm, bulkhead phân chia tài nguyên để một dependency hoặc nhóm request không thể chiếm toàn bộ năng lực xử lý.

Các cách triển khai phổ biến:

- **Thread pool riêng:** một nhóm công việc có pool worker riêng.
- **Connection pool riêng:** một dependency có giới hạn connection riêng.
- **Semaphore:** giới hạn số lời gọi đồng thời đến một dependency.
- **Queue có giới hạn:** ngăn hàng đợi tăng vô hạn khi consumer xử lý chậm.
- **Quota theo tenant hoặc nhóm ưu tiên:** ngăn một tenant hoặc nhóm request chiếm hết tài nguyên được chia sẻ.

Ví dụ, Checkout dùng các giới hạn riêng:

~~~mermaid
flowchart TD
    R[Checkout requests] --> D[Dispatch]
    D -->|inventory calls| I[Inventory bulkhead]
    D -->|payment calls| P[Payment bulkhead]
    D -->|pricing calls| C[Pricing bulkhead]
    I --> IT[Limited inventory workers]
    P --> PT[Limited payment workers]
    C --> CT[Limited pricing workers]
~~~

Nếu Inventory bị chậm và chiếm hết worker của pool riêng, Payment và Pricing vẫn còn năng lực xử lý. Bulkhead không làm Inventory nhanh hơn; nó giới hạn phạm vi ảnh hưởng của sự cố.

## 6. Chọn kích thước bulkhead theo năng lực và SLO

Giới hạn concurrency quá cao có thể không bảo vệ dependency hoặc caller. Giới hạn quá thấp làm từ chối request dù hệ thống vẫn còn năng lực.

Khi chọn kích thước, cần xem:

- Lưu lượng trung bình và đỉnh.
- Thời gian xử lý bình thường và khi tải cao.
- Số connection hoặc thread mà dependency có thể hỗ trợ.
- SLO và thời gian chờ tối đa của caller.
- Tài nguyên tổng của instance: CPU, bộ nhớ, thread và connection.
- Số instance trong hệ thống và tổng concurrency mà chúng tạo ra.
- Tỷ lệ request ưu tiên và request có thể trì hoãn.

Một cách ước lượng ban đầu là dùng định luật Little:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số request trung bình đang ở trong hệ thống.
- \(\lambda\) là throughput trung bình (request mỗi giây).
- \(W\) là thời gian xử lý trung bình tính bằng giây.

Ví dụ, một dependency nhận 40 request/giây và thời gian xử lý trung bình là 0,2 giây thì số request đang xử lý trung bình xấp xỉ 8. Đây chỉ là giá trị trung bình; capacity cần tính đến burst, phân bố latency, headroom và giới hạn downstream.

Không lấy số trung bình làm giới hạn cứng. Hãy đo percentile latency, queue depth, concurrency và tỷ lệ từ chối trong môi trường thực tế. Đặt giới hạn sao cho hệ thống có thể suy giảm có kiểm soát khi tải vượt năng lực.

## 7. Queue cần giới hạn và chính sách khi đầy

Một pool có giới hạn worker nhưng queue không giới hạn vẫn có thể tích lũy hàng nghìn request đang chờ. Những request này giữ bộ nhớ và có thể hết hạn trước khi được xử lý.

Queue cần có giới hạn và hành vi khi đầy:

- Từ chối sớm với lỗi quá tải có thể retry theo hướng dẫn.
- Trả kết quả degraded nếu nghiệp vụ cho phép.
- Đẩy công việc vào hàng đợi bền vững nếu có thể xử lý bất đồng bộ.
- Ưu tiên request quan trọng và loại bỏ công việc có thể bỏ qua theo chính sách.
- Dùng deadline để bỏ request đã hết giá trị trước khi bắt đầu xử lý.

Không nên để request chờ trong queue lâu hơn deadline của caller. Nếu caller đã timeout, tiếp tục xử lý một tác vụ không còn cần thiết có thể tiêu tốn tài nguyên và tạo side effect không mong muốn.

Queue bound, concurrency limit và timeout cần được thiết kế cùng nhau.

## 8. Bulkhead theo dependency, tenant và mức ưu tiên

Phạm vi bulkhead nên phản ánh failure domain hoặc mục tiêu công bằng tài nguyên.

### 8.1. Theo dependency

Mỗi dependency có pool hoặc semaphore riêng. Đây là lựa chọn thường dùng khi một dịch vụ ngoài có thể chậm hoặc lỗi độc lập với các dịch vụ khác.

Ví dụ, pool dành cho Payment không dùng chung worker với pool dành cho Recommendation. Sự cố Recommendation không chiếm tài nguyên của Payment.

### 8.2. Theo tenant

Trong hệ thống multi-tenant, một tenant có lưu lượng đột biến có thể chiếm hết tài nguyên. Có thể dùng quota hoặc semaphore theo tenant, kết hợp giới hạn tổng thể để tránh tạo quá nhiều pool.

Không nhất thiết tạo thread pool vật lý cho mỗi tenant. Có thể dùng admission control, token bucket hoặc quota theo khóa trong một scheduler chung.

### 8.3. Theo mức ưu tiên

Các request quan trọng có thể cần năng lực được bảo vệ riêng. Ví dụ, thao tác xác nhận đơn hàng có mức ưu tiên cao hơn tác vụ tạo báo cáo nền.

Phân loại ưu tiên cần minh bạch và công bằng. Nếu mọi request đều được đánh dấu high priority, cơ chế không còn ý nghĩa. Cần giới hạn tổng tài nguyên và có chính sách chống starvation cho nhóm ưu tiên thấp.

## 9. Kết hợp circuit breaker và bulkhead

Hai cơ chế giải quyết hai lớp bảo vệ khác nhau:

| Cơ chế | Câu hỏi chính | Hành động |
|---|---|---|
| Circuit breaker | Dependency có đang không khỏe đến mức nên ngừng gọi tạm thời không? | Mở circuit và fail fast |
| Bulkhead | Bao nhiêu tài nguyên được phép dành cho nhóm lời gọi này? | Giới hạn concurrency, pool hoặc queue |
| Timeout | Một lời gọi được phép chờ bao lâu? | Hủy hoặc kết thúc chờ khi deadline hết |
| Retry | Có nên thử lại lỗi tạm thời không? | Thử lại có giới hạn và backoff |
| Rate limiter | Tốc độ gửi request có vượt quota không? | Điều tiết tốc độ đầu vào |

Một luồng gọi có thể được cấu hình theo thứ tự khái niệm:

~~~mermaid
flowchart TD
    A[Incoming request] --> D[Deadline and timeout]
    D --> B[Circuit breaker]
    B -->|open| F[Fail fast or fallback]
    B -->|closed or probe allowed| H[Bulkhead admission]
    H -->|capacity available| C[Call dependency]
    H -->|capacity full| R[Reject or degrade]
    C --> S[Record result]
~~~

Thứ tự thực tế phụ thuộc thư viện và mục tiêu. Ví dụ, nếu bulkhead được đặt ngoài breaker, request có thể chiếm slot bulkhead trong khi breaker từ chối nhanh. Nếu breaker ngoài bulkhead, lời gọi bị chặn có thể không tiêu thụ slot. Cần hiểu semantics của thư viện đang dùng và đo tác động.

Với retry, mỗi lần thử không nên giữ một slot concurrency trong thời gian backoff. Nên giải phóng tài nguyên giữa các lần thử nếu kiến trúc cho phép, đồng thời giới hạn tổng thời gian của toàn bộ thao tác.

## 10. Timeout và retry phải có ngân sách

Circuit breaker không thay thế timeout. Nếu lời gọi có thể treo vô hạn, caller vẫn giữ tài nguyên trước khi breaker có đủ mẫu để mở.

Timeout cần phù hợp với deadline end-to-end. Ví dụ, nếu request tổng có deadline 2 giây, không thể để mỗi dependency tuần tự chờ 2 giây. Phải phân bổ ngân sách cho từng bước, bao gồm xử lý nội bộ và thời gian dự phòng.

Retry có thể khuếch đại tải khi dependency đang quá tải. Nếu mỗi request thử lại 3 lần, tải gửi đến dependency có thể tăng gấp nhiều lần đúng lúc nó đang yếu.

Nguyên tắc:

- Chỉ retry lỗi được phân loại là tạm thời.
- Giới hạn số lần retry và tổng thời gian.
- Dùng exponential backoff và jitter để tránh nhiều client retry cùng nhịp.
- Có retry budget theo request hoặc theo dependency.
- Không retry khi circuit đã mở.
- Tránh lồng retry ở nhiều tầng nếu không tính tổng số lần thử.
- Chỉ retry thao tác có tính idempotent hoặc có idempotency key phù hợp.

Một thao tác thanh toán timeout có thể đã được xử lý ở phía nhà cung cấp. Không được giả định timeout đồng nghĩa với thao tác chưa xảy ra.

## 11. Fallback phải trung thực với ngữ nghĩa nghiệp vụ

Khi circuit mở hoặc bulkhead hết capacity, caller cần một phản ứng có chủ đích. Fallback không phải lúc nào cũng có nghĩa là trả dữ liệu mặc định.

Một số lựa chọn:

- Trả dữ liệu cache có tuổi rõ ràng nếu nghiệp vụ cho phép stale data.
- Hiển thị trạng thái tạm thời hoặc yêu cầu thử lại sau.
- Bỏ qua một chức năng phụ trợ không thiết yếu.
- Đưa công việc vào queue bền vững để xử lý sau.
- Từ chối thao tác sớm nếu kết quả chính xác là bắt buộc.
- Dùng phương án dự phòng đã được phê duyệt và có ngữ nghĩa tương đương.

Ví dụ, nếu dịch vụ Recommendation lỗi, trang sản phẩm có thể hiển thị nội dung phổ biến hoặc bỏ khu vực gợi ý. Nhưng nếu Payment lỗi, không thể trả về “đã thanh toán” chỉ để giữ trải nghiệm người dùng.

Fallback cần công bố rõ:

- Dữ liệu có thể cũ đến mức nào?
- Tác vụ có được thực hiện sau hay đã bị từ chối?
- Người dùng có thể retry không?
- Có cần idempotency key để tránh tạo thao tác trùng?
- Consumer có biết kết quả đang ở trạng thái degraded không?

Fallback sai ngữ nghĩa có thể tạo lỗi dữ liệu khó phát hiện hơn lỗi timeout ban đầu.

## 12. Chọn phạm vi cô lập theo tác động nghiệp vụ

Không phải mọi dependency đều cần cùng mức bảo vệ. Hãy phân loại theo hậu quả khi lỗi:

| Dependency hoặc chức năng | Tác động khi lỗi | Phạm vi bảo vệ phù hợp |
|---|---|---|
| Recommendation | Mất gợi ý, luồng mua hàng vẫn có thể tiếp tục | Pool riêng, breaker và fallback bỏ qua |
| Payment authorization | Không thể xác nhận thanh toán an toàn | Pool riêng, breaker, timeout; fail closed |
| Inventory reservation | Không thể bảo đảm hàng được giữ | Pool riêng; không giả vờ có hàng |
| Audit logging | Có thể ảnh hưởng yêu cầu tuân thủ | Chính sách durability rõ; không tự động bỏ qua |
| Analytics export | Có thể xử lý trễ | Queue bền vững, giới hạn worker, retry có budget |

Các quyết định phải dựa trên yêu cầu nghiệp vụ, không chỉ khả năng kỹ thuật. Ví dụ, audit logging có thể được phép xử lý bất đồng bộ trong một số hệ thống, nhưng ở hệ thống khác phải nằm trong cùng giao dịch hoặc có bảo đảm lưu bền vững.

Cần phân biệt dependency thiết yếu với dependency phụ trợ. Không dùng fallback giống nhau cho cả hai loại.

## 13. Theo dõi trạng thái và tránh circuit breaker gây bất ngờ

Breaker và bulkhead cần được quan sát để nhóm vận hành biết hệ thống đang cô lập điều gì.

Các metric hữu ích:

- Số breaker ở trạng thái Closed, Open và Half-open.
- Số lần chuyển trạng thái và thời gian ở trạng thái Open.
- Số request bị fail fast do breaker.
- Tỷ lệ lời gọi lỗi và slow-call rate.
- Số slot bulkhead đang dùng và capacity tối đa.
- Queue depth, thời gian chờ và số request bị từ chối.
- Số lần timeout, retry và fallback.
- Tỷ lệ thành công sau khi circuit phục hồi.

Log nên có dependency, operation, trạng thái breaker, loại lỗi và correlation ID. Tránh log quá nhiều lần cho mọi request bị chặn khi breaker mở; có thể tổng hợp metric và log chuyển trạng thái để giảm noise.

Cảnh báo cần phân biệt circuit mở trong thời gian ngắn với circuit mở kéo dài. Một breaker mở có thể là cơ chế bảo vệ hoạt động đúng; điều quan trọng là tác động đến SLO và khả năng phục hồi của dependency.

## 14. Kiểm thử circuit breaker và bulkhead

Các cơ chế cô lập cần được kiểm thử với thời gian, concurrency và lỗi có kiểm soát.

### 14.1. Kiểm thử trạng thái circuit breaker

- Khi dependency thành công, breaker vẫn Closed.
- Khi đạt ngưỡng lỗi hoặc slow call, breaker chuyển Open.
- Khi Open, lời gọi mới bị từ chối nhanh và không gọi dependency.
- Sau thời gian chờ, Half-open chỉ cho phép số probe đã cấu hình.
- Probe thành công đưa breaker về Closed.
- Probe thất bại đưa breaker trở lại Open.
- Lỗi nghiệp vụ được phân loại đúng, không làm breaker mở sai.

Không nên dùng sleep dài trong unit test nếu thư viện hỗ trợ clock giả hoặc scheduler có thể điều khiển. Dùng thời gian giả giúp test ổn định và nhanh.

### 14.2. Kiểm thử bulkhead

- Khi concurrency dưới giới hạn, lời gọi được phép.
- Khi đạt giới hạn, lời gọi mới bị từ chối hoặc chờ theo chính sách.
- Khi một lời gọi hoàn tất, slot được giải phóng.
- Lỗi và timeout vẫn giải phóng slot.
- Một dependency bị nghẽn không làm cạn pool của dependency khác.
- Queue không vượt giới hạn và request hết deadline không tiếp tục chiếm tài nguyên.

### 14.3. Kiểm thử tích hợp và hỗn loạn có kiểm soát

Trong integration test hoặc staging, mô phỏng dependency chậm, lỗi kết nối, 5xx và phục hồi. Quan sát liệu:

- Tỷ lệ lỗi có bị giới hạn trong nhóm liên quan không?
- Chức năng độc lập có tiếp tục phục vụ không?
- Fallback có đúng ngữ nghĩa không?
- Khi dependency hồi phục, probe có đưa breaker về Closed không?
- Retry có làm tăng tải quá mức không?
- Queue và pool có trở về mức bình thường không?

Không nên chỉ kiểm tra rằng breaker chuyển trạng thái. Mục tiêu thực sự là chứng minh sự cố được khoanh vùng và hệ thống phục hồi có kiểm soát.

## 15. Những sai lầm thường gặp

**Dùng một breaker toàn cục cho mọi dependency.** Một dependency lỗi có thể chặn các chức năng khác vẫn khỏe. Chọn phạm vi theo failure domain và nhóm thao tác có đặc tính tương đồng.

**Tạo breaker riêng cho từng người dùng hoặc request.** Trạng thái bị phân mảnh, thiếu mẫu và khó quản trị. Chọn phạm vi có lưu lượng đủ và cardinality kiểm soát.

**Chỉ dựa vào tỷ lệ lỗi, bỏ qua lời gọi chậm.** Dependency có thể giữ tài nguyên mà không trả lỗi. Theo dõi slow calls và đặt timeout.

**Dùng bulkhead nhưng để queue vô hạn.** Worker được giới hạn nhưng bộ nhớ vẫn có thể cạn vì request chờ tích lũy. Giới hạn queue và đặt deadline.

**Dùng chung một pool cho mọi dependency.** Sự cố một dependency vẫn chiếm tài nguyên của các dependency khác. Tách pool hoặc semaphore theo nhóm failure phù hợp.

**Retry quá nhiều hoặc ở nhiều tầng.** Tải tăng khi dependency đang yếu. Dùng retry budget, backoff, jitter và idempotency.

**Fallback thành công giả.** Trả kết quả không đúng sự thật nghiệp vụ có thể gây sai dữ liệu. Chỉ fallback khi có phương án được hợp đồng cho phép.

**Mở breaker vì lỗi nghiệp vụ bình thường.** Phân loại lỗi và kết quả từ chối đúng cách để không mở circuit sai.

**Không kiểm thử phục hồi.** Breaker có thể mở đúng nhưng không bao giờ đóng lại do probe hoặc cấu hình sai. Kiểm thử cả Open, Half-open và Closed.

**Chọn giới hạn theo cảm tính.** Capacity cần dựa trên đo lường, SLO và tổng tải của các instance. Theo dõi và điều chỉnh theo bằng chứng.

## 16. Quy trình thiết kế phạm vi circuit breaker và bulkhead

Khi một dependency có thể gây lan truyền lỗi, hãy thực hiện:

1. **Xác định dependency và failure mode:** lỗi nhanh, chậm, timeout, cạn connection hay rate limit?
2. **Xác định phạm vi ảnh hưởng:** request nào, chức năng nào và tài nguyên nào đang bị chia sẻ?
3. **Phân loại thao tác:** thao tác đọc, ghi, idempotent, thiết yếu hay có thể degraded?
4. **Chọn breaker scope:** theo dependency hoặc nhóm operation có cùng failure mode và đủ lưu lượng.
5. **Định nghĩa lỗi được tính:** timeout, lỗi kết nối, 5xx, slow call; loại trừ lỗi nghiệp vụ phù hợp.
6. **Chọn cửa sổ và ngưỡng:** minimum calls, failure rate, slow-call threshold và thời gian Open dựa trên SLO.
7. **Chọn bulkhead:** pool, semaphore, connection hoặc queue riêng; đặt giới hạn và hành vi khi đầy.
8. **Đặt timeout và retry budget:** bảo đảm tổng thời gian nằm trong deadline của caller.
9. **Thiết kế fallback:** chỉ dùng khi đúng ngữ nghĩa và có thể quan sát trạng thái degraded.
10. **Kiểm thử lỗi và phục hồi:** mô phỏng chậm, lỗi liên tục, concurrency cao và dependency hồi phục.
11. **Theo dõi production:** quan sát breaker state, queue, concurrency, fallback và tác động đến SLO.

Bảng quyết định minh họa:

| Tình huống | Circuit breaker | Bulkhead | Fallback |
|---|---|---|---|
| Recommendation chậm | Theo dõi slow-call, mở khi vượt ngưỡng | Pool riêng, giới hạn concurrency | Bỏ khu vực gợi ý hoặc cache phù hợp |
| Payment lỗi 5xx | Breaker theo payment operation | Pool/connection riêng | Fail closed, thông báo thử lại |
| Inventory hết connection | Breaker theo dependency | Giới hạn connection và worker | Không xác nhận giữ hàng khi chưa có kết quả |
| Analytics backlog | Breaker nếu publisher/dependency lỗi liên tục | Worker và queue có giới hạn | Xử lý trễ qua queue bền vững |

## Kết luận

Circuit breaker và bulkhead là hai cơ chế bổ sung cho nhau để khoanh vùng sự cố. Circuit breaker ngừng lời gọi đến dependency đang có dấu hiệu không khỏe; bulkhead giới hạn tài nguyên để một nhóm công việc không làm cạn năng lực của nhóm khác. Hiệu quả phụ thuộc vào việc chọn đúng failure domain, phân loại lỗi, đặt timeout và giới hạn dựa trên SLO, đồng thời thiết kế fallback trung thực với nghiệp vụ. Hãy kiểm thử cả lúc lỗi lẫn lúc phục hồi và theo dõi trạng thái trong vận hành. Mục tiêu là giới hạn phạm vi ảnh hưởng để các chức năng độc lập tiếp tục hoạt động khi một dependency gặp sự cố.
