# Chia sẻ hạn mức giữa các tác vụ và ưu tiên thông báo quan trọng

## Vì sao mỗi tác vụ không thể tự dùng một hạn mức riêng

Trong ứng dụng Java/Spring, thông báo Slack có thể được tạo bởi nhiều nguồn: listener nhận sự kiện ticket, scheduler gửi báo cáo định kỳ, worker xử lý outbox, luồng xử lý sự cố và tác vụ gửi lại sau lỗi. Mỗi nguồn có thể chạy trên thread hoặc instance khác nhau, nhưng Slack vẫn nhìn thấy các request đến từ cùng Slack app và workspace.

Nếu mỗi service tự đặt một bộ đếm hoặc limiter riêng, tổng lưu lượng thực tế có thể vượt hạn mức Slack. Ví dụ, ba worker độc lập đều cho phép gửi một lượng request nhất định mỗi giây; khi chạy đồng thời, chúng cộng dồn lưu lượng vào cùng API method và workspace. Kết quả có thể là HTTP `429 Too Many Requests`, thông báo bị trễ và hàng đợi tiếp tục tăng.

Vì vậy, cần một chính sách điều tiết dùng chung giữa các tác vụ và các instance. Chính sách này phải biết request thuộc workspace, Slack app, API method và channel nào; đồng thời phải quyết định tác vụ nào được gửi trước khi ngân sách sẵn có được sử dụng hết.

```mermaid
flowchart TD
    A[Ticket listener] --> Q[Hàng đợi thông báo]
    B[Incident worker] --> Q
    C[Scheduler báo cáo] --> Q
    D[Outbox consumer] --> Q
    Q --> P[Dispatcher ưu tiên]
    P --> L[Rate limiter dùng chung]
    L --> S[Slack API]
    S --> R[Kết quả và Retry-After]
    R --> L
    R --> Q
```

Mục tiêu không phải gửi mọi tác vụ nhanh nhất có thể. Mục tiêu là sử dụng hạn mức có kiểm soát, giữ chỗ xử lý cho cảnh báo quan trọng và ngăn tác vụ ít quan trọng chiếm hết khả năng gửi.

## Xác định đúng phạm vi của hạn mức

Slack không có một con số duy nhất áp dụng cho mọi request. Hạn mức phụ thuộc API method, workspace, loại ứng dụng và một số quy tắc riêng của phương thức. Slack có thể thay đổi tier hoặc chính sách theo thời gian; cần kiểm tra tài liệu rate limit hiện hành cho từng method thay vì đóng cứng một con số vào code.

Đối với Web API, nên thiết kế limiter theo các khóa chia sẻ phù hợp:

| Phạm vi | Ví dụ khóa nội bộ | Mục đích |
|---|---|---|
| Workspace + app + method | `workspace:T1:app:A1:chat.postMessage` | Chia sẻ ngân sách của cùng method giữa mọi tác vụ gửi trong workspace đó |
| Channel đích | `workspace:T1:channel:C1:chat.postMessage` | Áp dụng thêm giới hạn theo channel khi method có quy tắc riêng cho đích |
| Conversation hoặc resource | `workspace:T1:conversation:C1` | Giữ thứ tự hoặc giới hạn riêng cho một luồng nghiệp vụ nếu cần |
| Installation/credential | `workspace:T1:installation:I1` | Chọn đúng token và kiểm soát trạng thái app đã cài |

Với `chat.postMessage`, cần tính đến giới hạn gửi theo channel bên cạnh các giới hạn API áp dụng cho workspace/method. Do đó, một dispatcher có thể cần lấy quyền từ cả bucket workspace-method và bucket channel trước khi gửi. Không nên dùng một bucket toàn cục cho mọi workspace hoặc một bucket riêng cho từng thread mà bỏ qua quota chia sẻ.

Các method khác có thể có phạm vi hoặc tier khác nhau. Ví dụ, đọc lịch sử channel và đăng message không nhất thiết dùng cùng bucket. Tách limiter theo method giúp một tác vụ đọc metadata không chiếm ngân sách gửi cảnh báo và ngược lại.

### Incoming Webhooks cần chính sách riêng

Incoming Webhooks không phải cùng một Web API method như `chat.postMessage`. Webhook có endpoint, cách xác thực và hành vi giới hạn riêng. Nếu hệ thống dùng cả webhook lẫn Web API, đừng gộp mọi request vào một bộ đếm không phân biệt. Hãy cấu hình limiter riêng cho từng transport/đích theo tài liệu Slack tương ứng, đồng thời vẫn dùng chung hàng đợi ưu tiên và cơ chế quan sát để điều phối thông báo.

## Chia sẻ limiter giữa nhiều thread và nhiều instance

Một `RateLimiter` trong bộ nhớ của JVM chỉ điều tiết các thread trong cùng tiến trình. Nếu ứng dụng chạy nhiều pod, mỗi pod có limiter riêng và không biết các pod khác đã tiêu thụ bao nhiêu ngân sách.

Ví dụ, bốn instance cùng cho phép một bucket gửi tới ngưỡng cục bộ. Tổng số request có thể cao gấp nhiều lần so với ý định của từng instance. Cùng vấn đề xuất hiện khi một instance có nhiều `@Async` executor hoặc nhiều consumer cùng gọi Slack.

Với hệ thống nhiều instance, nên dùng một bộ điều tiết dùng chung, chẳng hạn Redis hoặc database có thao tác cập nhật nguyên tử. Bộ điều tiết có thể cung cấp:

- Token bucket hoặc leaky bucket dùng chung theo khóa workspace/method.
- Bucket phụ theo channel cho method có giới hạn theo channel.
- Thời điểm `blocked_until` dùng chung khi Slack trả `429`.
- Giới hạn số request đang chạy đồng thời để tránh burst do nhiều worker cùng thức dậy.
- Thông tin cấu hình và metric để quan sát mức sử dụng.

Redis Lua script, transaction hoặc thao tác nguyên tử tương đương giúp việc kiểm tra và trừ token diễn ra như một đơn vị. Không thực hiện chuỗi `GET`, sau đó tự tính rồi `SET` không có đồng bộ; hai worker có thể cùng đọc một lượng token và cùng cho phép request vượt ngân sách.

### Token bucket dùng chung

Token bucket là mô hình dễ áp dụng cho điều tiết lưu lượng:

1. Mỗi bucket có dung lượng tối đa `capacity`.
2. Token được bổ sung theo tốc độ `refillRate`.
3. Một request chỉ được cấp phép khi bucket có đủ token.
4. Khi không đủ token, dispatcher tính thời điểm có thể thử lại hoặc chờ sự kiện bổ sung token.

Ví dụ minh họa: một bucket có dung lượng 5 token và được bổ sung 1 token mỗi giây có thể cho phép một burst nhỏ, sau đó duy trì tốc độ trung bình theo cấu hình. Đây chỉ là ví dụ giải thích thuật toán, không phải hạn mức Slack. Giá trị thực tế phải thấp hơn hoặc bằng chính sách Slack áp dụng và được cấu hình theo method/workspace.

Khi có bucket workspace-method và bucket channel, một lần gửi chỉ được thực hiện khi cả hai đều cấp phép. Việc kiểm tra và tiêu thụ token của hai bucket nên được thực hiện nguyên tử trong cùng một thao tác điều phối để tránh trường hợp đã trừ token ở bucket này nhưng không lấy được bucket kia. Nếu không thể thực hiện nguyên tử, cần thiết kế reservation/rollback có kiểm soát hoặc chấp nhận một lượng hụt ngân sách nhỏ, không được phát request khi thiếu một trong các permit bắt buộc.

### Token bucket không thay thế giới hạn concurrency

Rate limiter kiểm soát tốc độ bắt đầu request. Semaphore hoặc giới hạn in-flight kiểm soát số request đang chờ phản hồi. Hai cơ chế giải quyết hai vấn đề khác nhau.

Nếu Slack phản hồi chậm, dù tốc độ gửi đã được giới hạn, số request đồng thời vẫn có thể tăng và giữ nhiều connection/thread. Nên đặt cả:

- Giới hạn tốc độ theo bucket.
- Giới hạn số request đang chạy theo workspace/method hoặc client pool.
- Timeout kết nối và timeout response hợp lý.
- Hàng đợi có giới hạn và chính sách khi quá tải.

Không tăng số thread để xử lý backlog mà không xem xét rate limit. Thêm worker có thể chỉ làm nhiều request cùng đợi Slack hoặc nhận `429`.

## Dùng một dispatcher chung thay vì để từng service tự gọi Slack

Các service nghiệp vụ nên tạo delivery record và đưa vào hàng đợi. Dispatcher là thành phần duy nhất chịu trách nhiệm chọn công việc, kiểm tra hạn mức, gọi Slack và ghi nhận kết quả. Cách tổ chức này giúp mọi tác vụ chia sẻ cùng một chính sách.

Một delivery record có thể lưu các trường sau:

| Trường | Ý nghĩa |
|---|---|
| `delivery_id` | ID duy nhất của công việc gửi |
| `workspace_id` | Workspace Slack đích |
| `method` / `transport` | Web API method hoặc Incoming Webhook |
| `channel_id` | Channel đích nếu có |
| `priority` | Mức ưu tiên nghiệp vụ |
| `event_id` | ID sự kiện nguồn để chống tạo delivery record trùng |
| `status` | `PENDING`, `SENDING`, `RETRY_WAIT`, `SENT`, `FAILED` |
| `next_attempt_at` | Thời điểm sớm nhất có thể gửi lại |
| `attempt_count` | Số lần thử đã thực hiện |
| `created_at` | Thời điểm công việc được tạo |

Một scheduler/dispatcher có thể lấy công việc đủ điều kiện theo thứ tự ưu tiên, nhưng phải kiểm tra bucket tương ứng trước khi claim hoặc trước khi phát request. Tránh claim hàng loạt rồi để nhiều delivery giữ lease trong lúc chờ token; điều đó làm giảm khả năng phục hồi và tạo hàng đợi ẩn trong worker.

Không để mỗi service gọi Slack trực tiếp và tự thực hiện retry riêng. Nếu listener, scheduler và outbox worker đều có vòng retry độc lập, chúng có thể cùng phát lại khi Slack phục hồi và tạo một đợt burst mới.

## Ưu tiên cảnh báo quan trọng mà vẫn công bằng

Khi hạn mức sắp hết, không phải mọi thông báo đều có cùng giá trị. Cảnh báo P1 về sự cố đang ảnh hưởng người dùng cần được xử lý trước báo cáo định kỳ hoặc thông báo trạng thái ít quan trọng. Tuy nhiên, nếu luôn lấy mức ưu tiên cao nhất mà không có chính sách công bằng, tác vụ ưu tiên thấp có thể bị đói vô thời hạn.

Một phân loại tham khảo:

| Mức | Ví dụ | Chính sách gợi ý |
|---|---|---|
| P0 – Critical | Sự cố diện rộng, nguy cơ mất an toàn hoặc dịch vụ chính ngừng hoạt động | Được xếp trước; dùng ngân sách ưu tiên đã dành sẵn; cảnh báo khi không thể gửi trong deadline |
| P1 – High | Ticket khẩn cấp, incident cần on-call phản hồi | Ưu tiên cao; giới hạn retry và giữ thứ tự theo incident |
| P2 – Normal | Ticket mới, cập nhật tiến độ thông thường | Dùng phần ngân sách chia sẻ còn lại; có thể gom nhiều cập nhật |
| P3 – Bulk/Low | Báo cáo định kỳ, thống kê hoặc thông báo không khẩn | Điều tiết chặt, gửi theo batch hoặc ngoài giờ cao điểm |

Mức ưu tiên phải được xác định từ quy tắc nghiệp vụ và nguồn sự kiện đáng tin cậy. Không cho phép client bên ngoài tự đặt `P0` chỉ bằng cách gửi một trường trong payload.

### Dành trước ngân sách cho cảnh báo khẩn cấp

Có thể dành một phần ngân sách cục bộ cho P0/P1 bằng cách giới hạn tốc độ P2/P3 thấp hơn tổng ngân sách bucket. Ví dụ, nếu cấu hình nội bộ cho phép tổng tốc độ mục tiêu là `R`, dispatcher có thể đặt trần riêng cho lưu lượng thấp hơn `R` để luôn còn một phần khả năng xử lý cho cảnh báo quan trọng.

Phần dành trước này là chính sách điều phối của ứng dụng, không phải quota riêng Slack cấp. P0/P1 vẫn phải đi qua bucket Slack dùng chung và tuân thủ mọi `429`/`Retry-After`. Không được vượt hạn mức Slack chỉ vì message có priority cao.

Không nên dành quá nhiều ngân sách cho P0/P1 nếu lượng cảnh báo khẩn cấp thường xuyên cao; khi đó cần giảm nhiễu ở nguồn, gộp sự kiện hoặc xem lại tiêu chí ưu tiên. Dành trước quá ít thì không bảo vệ được cảnh báo; dành quá nhiều thì làm giảm throughput bình thường.

### Weighted fair queuing và aging

Một cách đơn giản là dùng hàng đợi riêng theo mức ưu tiên và phân bổ lượt lấy công việc theo trọng số. Ví dụ, trong một chu kỳ dispatcher có thể xử lý nhiều P1 hơn P2, nhưng vẫn dành lượt cho P2/P3 nếu chúng đã chờ lâu.

Một phương án khác là tính điểm động:

`effectivePriority = basePriority + agingFactor * waitingTime`

Ở đây, `basePriority` cao hơn cho công việc khẩn cấp; `waitingTime` tăng dần khi delivery chờ. Công thức là mô hình khái niệm, cần giới hạn mức tăng và thiết kế sao cho P0 vẫn giữ quyền ưu tiên khi có sự cố thực sự.

Fairness cũng cần xét theo tenant/workspace và channel. Một workspace có lượng bulk lớn không nên chiếm toàn bộ dispatcher khiến workspace khác không gửi được cảnh báo. Có thể áp dụng weighted fair scheduling theo workspace trước, rồi theo priority trong workspace.

### Giữ thứ tự của các thông báo liên quan

Ưu tiên có thể làm đảo thứ tự. Ví dụ, một message “incident đã đóng” không nên xuất hiện trước message “incident đã mở” nếu cả hai thuộc cùng một incident. Hãy dùng partition key theo ticket/incident hoặc conversation để giữ thứ tự trong cùng luồng nghiệp vụ, đồng thời vẫn cho phép các incident khác được xử lý song song.

Nếu một delivery bị chờ `Retry-After`, đừng để nó chặn mọi channel hoặc workspace khác. Phân vùng hàng đợi theo rate-limit key giúp dispatcher tiếp tục xử lý bucket không bị chặn. Trong cùng một luồng cần thứ tự, có thể giữ các message tiếp sau chờ message trước hoàn tất hoặc được xử lý theo quy tắc rõ ràng.

## Xử lý HTTP 429 trên toàn bộ tác vụ dùng chung bucket

Khi Slack trả HTTP `429`, response có header `Retry-After` cho biết cần chờ bao lâu trước khi gọi lại. Nếu mỗi worker chỉ tự chờ riêng, những worker khác vẫn có thể tiếp tục gọi cùng method/workspace và nhận thêm `429`.

Dispatcher cần cập nhật trạng thái cooldown dùng chung để mọi instance nhìn thấy:

1. Đọc `Retry-After` từ response.
2. Xác định bucket bị ảnh hưởng theo phạm vi rate limit của method và workspace; nếu Slack không cung cấp đủ thông tin để thu hẹp phạm vi, chọn bucket bảo thủ hơn.
3. Cập nhật `blocked_until` trong kho dùng chung bằng thời điểm hiện tại cộng thời gian chờ.
4. Đưa delivery hiện tại về `RETRY_WAIT` với `next_attempt_at` phù hợp.
5. Các worker khác kiểm tra `blocked_until` trước khi gửi request thuộc cùng bucket.
6. Sau thời gian chờ, dispatcher tiếp tục điều phối theo priority và fairness, không cho tất cả worker phát đồng loạt một burst mới.

Không áp dụng cooldown toàn cục cho mọi workspace và mọi method nếu chỉ một bucket bị giới hạn; điều đó làm giảm throughput không cần thiết. Ngược lại, cũng không thu hẹp cooldown xuống một thread đơn lẻ nếu rate limit thực tế áp dụng cho cả workspace/method.

Ví dụ bản ghi bucket dùng chung:

```text
key: slack:T1:A1:chat.postMessage
blocked_until: 2026-12-13T11:40:30Z
last_retry_after_seconds: 30
updated_by: worker-2
```

Đây là dữ liệu minh họa. Không ghi token vào key; dùng ID workspace/app/method và channel đã được phép lưu. Khi nhiều worker cùng nhận 429, cập nhật `blocked_until` theo giá trị lớn nhất hiện có để không vô tình rút ngắn thời gian chờ do response đến sau có thời gian ngắn hơn.

Sau cooldown, tiếp tục dùng token bucket và giới hạn concurrency để khởi động lại từ từ. Một đợt retry đồng loạt đúng thời điểm hết cooldown có thể tạo ra một burst mới và lập tức bị giới hạn lần nữa.

## Giảm tải trước khi gửi

Điều tiết tốt nhất thường bắt đầu từ việc giảm số message cần gửi. Có thể áp dụng:

- **Deduplicate:** gộp các sự kiện lặp cùng ticket hoặc incident trong một cửa sổ thời gian.
- **Coalesce:** thay nhiều cập nhật trạng thái liên tiếp bằng một message tổng hợp hoặc cập nhật message hiện có khi đã biết `channel` và `ts`.
- **Batch:** gửi báo cáo thống kê theo lô thay vì một message cho mỗi bản ghi.
- **Debounce:** chờ một khoảng ngắn để gom các thay đổi liên tiếp trước khi gửi trạng thái mới nhất.
- **Suppress:** bỏ qua thông báo có mức độ thấp khi trạng thái chưa thay đổi đáng kể.
- **Digest:** gom các thông báo P2/P3 thành bản tổng hợp theo chu kỳ.

Không gộp các cảnh báo P0/P1 nếu việc gộp làm mất thông tin cần hành động ngay. Quy tắc coalesce cần giữ event ID và liên kết tới các đối tượng nguồn để người nhận vẫn truy vết được.

Ví dụ, nếu một service liên tục phát 20 sự kiện “CPU cao” cho cùng một host trong vài phút, có thể gửi một cảnh báo mở đầu rồi cập nhật cùng message hoặc thread với số lần lặp và trạng thái gần nhất. Với sự cố mới có ảnh hưởng khác, tạo cảnh báo riêng theo chính sách.

## Ví dụ thiết kế Java/Spring

Nên tách trách nhiệm thành các thành phần:

- `SlackDeliveryRepository`: lưu delivery và trạng thái bền vững.
- `SlackPriorityDispatcher`: chọn delivery theo priority, aging, fairness và partition key.
- `SharedSlackRateLimiter`: cấp permit từ bucket dùng chung.
- `SlackGateway`: gọi Slack SDK hoặc Incoming Webhook.
- `SlackRetryScheduler`: xử lý `Retry-After`, backoff và thời điểm gửi lại.
- `SlackDeliveryMetrics`: ghi metric về queue, bucket và kết quả.

Một giao diện limiter có thể như sau:

```java
public record SlackRateLimitKey(
    String workspaceId,
    String appId,
    String method,
    String channelId
) {}

public sealed interface PermitResult {
    record Granted() implements PermitResult {}
    record WaitUntil(Instant retryAt) implements PermitResult {}
}

public interface SharedSlackRateLimiter {
    PermitResult acquire(SlackRateLimitKey key, int priority);
    void blockUntil(SlackRateLimitKey key, Instant blockedUntil);
}
```

`channelId` có thể null với method không áp dụng bucket theo channel. Implementation cần xác định bucket workspace-method và bucket channel tương ứng; `acquire` phải kiểm tra cả hai. `priority` có thể dùng để áp dụng reservation hoặc admission policy nội bộ, nhưng không được thay đổi hạn mức Slack hoặc bỏ qua cooldown.

Dispatcher minh họa:

```java
public void dispatch(Delivery delivery) {
    SlackRateLimitKey key = rateLimitKeyFactory.forDelivery(delivery);
    PermitResult permit = rateLimiter.acquire(key, delivery.priority());

    if (permit instanceof PermitResult.WaitUntil wait) {
        repository.defer(delivery.id(), wait.retryAt(), "RATE_LIMIT_BUDGET");
        return;
    }

    repository.markSending(delivery.id());
    SlackSendResult result = slackGateway.send(delivery);
    resultHandler.handle(delivery, result);
}
```

Đây là luồng khái niệm; trong triển khai thật, claim delivery và acquire permit cần phối hợp để tránh nhiều worker cùng gửi. Không giữ database transaction mở khi gọi Redis hoặc Slack. Cần giải phóng reservation nếu việc claim thất bại, và có timeout/lease để xử lý worker dừng giữa lúc đã lấy permit.

### Lưu cooldown dùng chung

Khi gateway nhận 429:

```java
public void onRateLimited(
        SlackRateLimitKey key,
        Duration retryAfter,
        Delivery delivery) {

    Instant blockedUntil = clock.instant().plus(retryAfter);
    rateLimiter.blockUntil(key, blockedUntil);
    repository.defer(delivery.id(), blockedUntil, "SLACK_429");
}
```

Trong production, `blockUntil` phải cập nhật trạng thái dùng chung một cách nguyên tử và không cho phép response đến sau ghi đè bằng thời điểm sớm hơn. Hãy lưu thời điểm theo UTC, xử lý giá trị `Retry-After` hợp lệ và có fallback bảo thủ nếu header thiếu hoặc không parse được.

## Theo dõi và cảnh báo về tình trạng điều tiết

Rate limiter có thể ngăn gửi quá nhanh nhưng cũng có thể làm cảnh báo bị trì hoãn nếu cấu hình sai hoặc hàng đợi tăng liên tục. Cần quan sát cả lưu lượng và độ trễ.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| `slack_delivery_queue_depth{priority}` | Số delivery đang chờ theo mức ưu tiên |
| `slack_delivery_oldest_age_seconds{priority}` | Tuổi của delivery chờ lâu nhất trong mỗi mức |
| `slack_rate_limit_tokens` | Số token còn lại theo bucket nội bộ |
| `slack_rate_limit_wait_seconds` | Thời gian delivery phải chờ permit |
| `slack_http_429_total{workspace,method}` | Số lần nhận HTTP 429 theo phạm vi đã làm sạch |
| `slack_delivery_sent_total{priority}` | Số thông báo gửi thành công theo mức ưu tiên |
| `slack_delivery_rejected_total` | Số công việc không được nhận hoặc bị từ chối do quá tải |
| `slack_delivery_retry_total{reason}` | Số lần retry theo nguyên nhân |
| `slack_delivery_deadline_miss_total{priority}` | Số cảnh báo vượt deadline gửi mong muốn |

Không dùng token, webhook URL, nội dung message hoặc ID người dùng làm label metric có cardinality cao. Workspace/channel ID chỉ dùng nếu hệ thống có số lượng hữu hạn và chính sách telemetry cho phép; nếu không, dùng nhóm định danh đã chuẩn hóa.

Đặt cảnh báo vận hành khi P0/P1 chờ quá deadline, queue tăng liên tục, bucket bị cooldown kéo dài, tỷ lệ 429 tăng hoặc số delivery `UNKNOWN` vượt ngưỡng. Không chỉ theo dõi tổng queue depth; một queue lớn toàn P3 có ý nghĩa khác với một P1 đang chờ lâu.

## Kiểm thử limiter dùng chung và ưu tiên

Kiểm thử cần chạy nhiều worker/instance giả lập cùng sử dụng một bucket để phát hiện lỗi chỉ xuất hiện khi có cạnh tranh.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Nhiều thread trong một JVM cùng xin permit | Atomic limiter không cấp vượt ngân sách đã cấu hình |
| Hai instance dùng cùng Redis bucket | Tổng request được cấp phép tuân theo một ngân sách chung |
| Hai workspace khác nhau gửi cùng method | Bucket tách biệt theo workspace |
| Hai method khác nhau trong cùng workspace | Bucket tách biệt nếu Slack áp dụng quota riêng theo method |
| Nhiều channel cùng dùng `chat.postMessage` | Vừa tuân thủ bucket workspace/method vừa tuân thủ bucket channel |
| Một channel bị 429 | Cooldown áp dụng đúng phạm vi; bucket không liên quan vẫn có thể chạy |
| Worker khác nhận cùng cooldown | Không phát request trước `blocked_until` |
| Nhiều worker thức dậy sau cooldown | Dispatcher phân phối dần, không tạo burst đồng loạt |
| P0/P1 và P3 cùng chờ | P0/P1 được ưu tiên theo chính sách nhưng P3 không bị đói vô hạn |
| P3 liên tục tăng | Aging/fairness vẫn cấp lượt theo chính sách và phát cảnh báo backlog |
| Một incident có nhiều cập nhật | Thứ tự theo incident được giữ hoặc coalesce theo quy tắc |
| Executor/hàng đợi đầy | Delivery được defer hoặc lưu bền vững; không mất âm thầm |
| Redis hoặc limiter dùng chung mất kết nối | Áp dụng chế độ fail-safe đã định nghĩa; không để mỗi instance tự mở toàn bộ tốc độ |

Nên kiểm thử bằng clock giả để xác minh refill và `Retry-After` mà không chờ thời gian thật. Với Redis, chạy test tích hợp để kiểm tra tính nguyên tử của script hoặc transaction. Dùng Slack workspace staging để xác minh hành vi response 429 khi có thể; không tạo tải kiểm thử trên workspace production.

## Checklist trước khi phát hành

- [ ] Đã lập danh sách API method và transport thực sự được dùng.
- [ ] Bucket được khóa theo workspace/app/method; method có giới hạn theo channel có bucket phụ.
- [ ] Incoming Webhooks và Web API có chính sách limiter phù hợp riêng.
- [ ] Tất cả service, executor và instance dùng cùng limiter/dispatcher.
- [ ] Token bucket hoặc leaky bucket được cập nhật nguyên tử.
- [ ] Có giới hạn concurrency, timeout và hàng đợi hữu hạn bên cạnh rate limiter.
- [ ] Có hàng đợi ưu tiên, ngân sách nội bộ dành cho P0/P1 và cơ chế fairness/aging.
- [ ] Có partition key để giữ thứ tự các message cùng ticket hoặc incident.
- [ ] HTTP 429 cập nhật cooldown dùng chung theo phạm vi rate limit thích hợp.
- [ ] Mọi worker tuân thủ `Retry-After`; không retry đồng loạt ngay khi cooldown kết thúc.
- [ ] Không để task P3 chiếm hết ngân sách hoặc bị đói vô hạn.
- [ ] Có deduplicate, coalesce, batch hoặc digest cho thông báo ít quan trọng.
- [ ] Có metric queue age, 429, rate-limit wait, retry và deadline miss theo priority.
- [ ] Có chế độ fail-safe khi kho limiter dùng chung không khả dụng.
- [ ] Đã kiểm thử nhiều instance, nhiều workspace, nhiều channel và tình huống cooldown.

## Kết luận

Khi nhiều tác vụ cùng gửi Slack, limiter riêng trong từng thread hoặc JVM không thể bảo vệ hạn mức dùng chung. Hãy điều phối tập trung theo workspace, app, method và channel khi cần; dùng bucket được cập nhật nguyên tử giữa mọi instance; kết hợp giới hạn concurrency với hàng đợi hữu hạn. Dispatcher nên dành khả năng xử lý cho P0/P1 nhưng vẫn áp dụng fairness và aging để thông báo thường không bị đói. Khi nhận HTTP 429, cập nhật cooldown dùng chung theo đúng phạm vi, tuân thủ `Retry-After` và khởi động lại lưu lượng từ từ. Cách tổ chức này giúp cảnh báo quan trọng có cơ hội được gửi đúng lúc mà vẫn tôn trọng giới hạn Slack và tránh làm nhiễu channel.
