# Ước lượng thông lượng theo workspace, channel và khả năng chịu tải của Slack

## Thông lượng Slack bị giới hạn ở nhiều tầng

Khi thiết kế notification service, số worker hoặc số request mỗi giây của ứng dụng không phải là thông lượng gửi thực tế. Slack áp dụng giới hạn theo method và workspace; riêng việc đăng message còn có hướng dẫn tốc độ theo channel. Đồng thời, ứng dụng có giới hạn riêng về hàng đợi, worker, kết nối HTTP, database và khả năng xử lý retry.

Vì vậy, cần ước lượng thông lượng theo từng tầng và chọn giới hạn nhỏ nhất làm trần vận hành. Một cụm Spring Boot có thể xử lý hàng nghìn request mỗi giây nhưng vẫn chỉ nên phát message tới một channel theo nhịp bền vững mà Slack cho phép.

Ba câu hỏi cần trả lời:

1. **Mỗi channel cần nhận bao nhiêu message trong một giây hoặc một phút?**
2. **Tổng số request của cùng Slack method trong một workspace/app có nằm trong quota hiện hành không?**
3. **Ứng dụng có thể xếp hàng, điều tiết, retry và drain backlog mà không làm mất thứ tự hoặc tạo message trùng không?**

```mermaid
flowchart TD
    A[Business events] --> B[Fan-out và destination routing]
    B --> C[Queue theo workspace/channel]
    C --> D[Distributed channel limiter]
    D --> E[Workspace/method limiter]
    E --> F[Worker và HTTP connection pool]
    F --> G[Slack Web API hoặc Incoming Webhook]
    G --> H[Response: accepted / 429 / error / unknown]
    H --> I[Evidence, metrics và retry schedule]
```

Với `SUPPORT_NOTIFICATION_SLACK`, mục tiêu không phải đẩy request nhanh nhất có thể. Mục tiêu là duy trì tốc độ gửi ổn định, tôn trọng giới hạn Slack, ưu tiên đúng cảnh báo và giữ backlog trong phạm vi thời gian mà nghiệp vụ chấp nhận.

## Phân biệt giới hạn theo channel và quota theo workspace/method

### Tốc độ đăng message vào một channel

Slack công bố hướng dẫn chung rằng ứng dụng nên giới hạn việc đăng message vào một channel ở khoảng **một message mỗi giây**. Có thể có burst ngắn được chấp nhận, nhưng không nên coi burst là thông lượng bền vững hoặc một quota được bảo đảm. Khi lập kế hoạch tải, lấy khoảng một message/giây/channel làm baseline bảo thủ cho việc đăng message và xác minh tài liệu Slack hiện hành cho method/transport đang dùng.

Giới hạn này liên quan tới channel đích. Nếu một channel có nhiều nguồn sự kiện hoặc nhiều service cùng gửi, tổng lưu lượng của tất cả nguồn phải được điều tiết chung. Mỗi JVM tự giới hạn một message/giây vẫn có thể vượt ngưỡng khi chạy nhiều instance.

### Rate limit theo method và workspace

Slack Web API áp dụng rate limit theo method. Mỗi method có tier/điều kiện riêng; quota có thể thay đổi theo loại app, cách phân phối app và chính sách Slack đang áp dụng. Không lấy giới hạn của `chat.postMessage` để suy ra giới hạn của `conversations.history`, `files.*` hoặc method khác.

Khi nhiều worker cùng gọi một method cho cùng workspace, chúng cần chia sẻ cùng một bucket limiter theo đúng phạm vi Slack quy định. Đừng mặc định rằng mỗi channel có quota Web API độc lập hoặc rằng mỗi instance của ứng dụng được cấp quota riêng.

Slack có thể trả HTTP `429 Too Many Requests` và header `Retry-After`. Giá trị này cho biết thời gian cần chờ trước khi thử lại request bị giới hạn. Phản hồi thực tế của Slack là căn cứ vận hành; limiter nội bộ không được vượt qua `Retry-After` chỉ vì cấu hình dự kiến còn quota.

### Giới hạn của chính ứng dụng

Ngay cả khi Slack còn quota, ứng dụng vẫn có thể bị giới hạn bởi:

- Số worker đang xử lý và tốc độ lấy việc khỏi queue.
- HTTP connection pool, timeout và DNS/TLS handshake.
- Database throughput khi ghi attempt, evidence và trạng thái delivery.
- Redis hoặc kho limiter phân tán.
- CPU/memory khi render Block Kit, đính kèm file hoặc mã hóa payload.
- Tốc độ của dịch vụ nguồn và độ trễ khi lấy dữ liệu cho message.

Thông lượng hữu ích là thông lượng end-to-end đã được Slack chấp nhận và được ứng dụng ghi nhận bền vững, không phải số task mà executor đã bắt đầu.

## Mô hình thông lượng

### Tính lưu lượng đầu vào từ business event

Gọi:

- `E`: số business event trung bình mỗi giây trong một workspace.
- `F`: số Slack message trung bình được tạo cho mỗi event sau fan-out.
- `M`: tổng message request trung bình mỗi giây.

Khi đó:

\[
M = E \times F
\]

Nếu mỗi event tạo một message vào một channel thì `F = 1`. Nếu một incident được gửi tới channel on-call, channel service owner và channel quản lý thì `F = 3`. Phải tính fan-out trước khi so sánh với quota; số event không đồng nghĩa với số Slack request.

Với nhiều workspace, tính riêng từng workspace và từng channel. Một event có thể tạo nhiều message trong nhiều workspace, vì vậy destination routing cần xác định bucket tương ứng trước khi gửi.

### Giới hạn của từng channel

Với channel `i`, đặt:

- `λᵢ`: tốc độ message đến channel i (message/giây).
- `μᵢ`: tốc độ gửi bền vững được cấu hình cho channel i.
- `Cᵢ`: giới hạn lập kế hoạch theo hướng dẫn Slack cho channel đó.

Chọn:

\[
\mu_i \leq C_i
\]

Đối với message posting thông thường, có thể bắt đầu bằng `Cᵢ ≈ 1 message/giây/channel` làm baseline lập kế hoạch, rồi hạ thấp hơn để có headroom. Không dùng burst ngắn làm giá trị `Cᵢ` trong capacity planning.

### Giới hạn tổng theo workspace và method

Đặt `W` là trần thông lượng request của method trong workspace theo quota hiện hành, quy đổi về request/giây cho cửa sổ đo phù hợp. Gọi `A` là năng lực xử lý của ứng dụng và `H` là năng lực hạ tầng/HTTP.

Với một workspace có nhiều channel, tổng thông lượng không vượt quá:

\[
T_{workspace} \leq \min\left(\sum_i \mu_i,\ W,\ A,\ H\right)
\]

Đây là mô hình capacity planning. `W` không phải một hằng số dùng chung cho mọi Slack method; lấy quota từ tài liệu hiện hành và quan sát 429 trong workspace/app thật. Nếu method có quota theo cửa sổ phút thay vì một tốc độ đều, limiter cần mô hình đúng cửa sổ đó thay vì chỉ chuyển thành một số request/giây rồi cho phép burst tùy ý.

Với một channel riêng lẻ:

\[
T_{channel_i} \leq \min(\mu_i,\ W_{remaining},\ A_{remaining})
\]

`W_remaining` và `A_remaining` là phần quota/năng lực còn lại sau khi các channel khác dùng chung. Điều này giải thích vì sao một channel có thể chưa chạm giới hạn riêng nhưng vẫn nhận 429 do workspace/method bucket đã cạn.

### Không đồng nhất concurrency với throughput

Concurrency là số request đang chạy cùng lúc; throughput là số request hoàn tất trong một đơn vị thời gian. Tăng số worker không làm tăng quota Slack. Nếu tăng concurrency quá cao, ứng dụng có thể tạo burst, nhận nhiều 429, tăng retry và làm backlog lớn hơn.

Định luật Little có thể giúp ước lượng số request đang xử lý:

\[
L = \lambda \times R
\]

Trong đó `L` là số request trung bình đang ở trong hệ thống, `λ` là throughput và `R` là thời gian xử lý trung bình. Ví dụ nếu ứng dụng gửi ổn định 4 request/giây và thời gian response trung bình là 0,25 giây thì trung bình khoảng một request đang chờ response. Con số này dùng để ước lượng connection pool/worker, không phải quyền gửi 4 request/giây tới Slack.

## Ví dụ tính thông lượng cho một workspace

Giả sử workspace Support có 8 channel nhận cảnh báo. Lưu lượng dự kiến:

| Channel | Message trung bình | Lưu lượng đến |
|---|---:|---:|
| `#support-critical` | 90/phút | 1,50 msg/s |
| `#support-oncall` | 36/phút | 0,60 msg/s |
| `#support-billing` | 18/phút | 0,30 msg/s |
| `#support-platform` | 24/phút | 0,40 msg/s |
| 4 channel còn lại | 12/phút mỗi channel | 0,20 msg/s mỗi channel |

Tổng lưu lượng là:

\[
M = 1.50 + 0.60 + 0.30 + 0.40 + 4(0.20) = 3.60\ msg/s
\]

Theo baseline một message/giây/channel, `#support-critical` nhận 1,50 msg/s, cao hơn nhịp lập kế hoạch. Channel này cần gom nhóm, digest, giảm tần suất hoặc phân loại sự kiện trước khi gửi. Các channel còn lại nằm dưới baseline channel, nhưng tổng 3,60 msg/s vẫn phải được đối chiếu với quota method/workspace và năng lực ứng dụng.

Giả sử quota workspace/method mà nhóm đã xác minh cho môi trường đó cho phép tối đa 3 request/giây theo mô hình lập kế hoạch, còn năng lực ứng dụng là 10 request/giây. Tổng trần khi đó là:

\[
T_{workspace} \leq \min(\sum_i \mu_i, 3, 10)
\]

Ngay cả khi tổng channel pacing cho phép cao hơn, workspace/method bucket vẫn giới hạn ở 3 request/giây. Con số 3 ở ví dụ là giả định minh họa, không phải quota chung do Slack công bố. Trong triển khai thật, thay bằng quota method/app/workspace đã được xác minh.

## Ước lượng backlog và thời gian drain

Khi lưu lượng đến lớn hơn tốc độ gửi, queue tăng. Đặt:

- `λ`: tốc độ message đến (message/giây).
- `μ`: tốc độ gửi được chấp nhận bền vững (message/giây).
- `B`: số message đang chờ.

Nếu `λ > μ`, backlog tăng xấp xỉ:

\[
\Delta B = (\lambda - \mu) \times t
\]

Nếu nguồn event dừng và ứng dụng chỉ drain backlog, thời gian tối thiểu lý thuyết là:

\[
t_{drain} = \frac{B}{\mu}
\]

Nếu vẫn có lưu lượng mới đến trong lúc drain và `μ > λ`, thời gian giảm backlog về 0 xấp xỉ:

\[
t_{drain} = \frac{B}{\mu - \lambda}
\]

Ví dụ có 1.200 message đang chờ. Slack pacing và workspace quota cho phép hệ thống gửi 4 msg/s; trong khi drain vẫn có 1 msg/s mới đến. Tốc độ giảm backlog là 3 msg/s, vì vậy:

\[
t_{drain} = \frac{1200}{4 - 1} = 400\ giây
\]

Tức khoảng 6 phút 40 giây trong mô hình lý tưởng. Thực tế cần cộng thời gian retry, lỗi vĩnh viễn, payload render, database và biến động quota. Nếu `μ ≤ λ`, backlog không thể tự giảm; cần giảm event, gom message hoặc tăng số channel/destination được phê duyệt.

### SLO cho độ trễ hàng đợi

Không chỉ đặt mục tiêu “queue không mất message”. Cần quy định độ trễ tối đa từ event tới Slack accepted theo loại thông báo. Ví dụ:

| Mức | Mục tiêu minh họa | Chính sách khi backlog tăng |
|---|---|---|
| Critical | Gửi trong vài giây nếu quota cho phép | Ưu tiên cao, gộp duplicate, không bỏ qua limiter |
| High | Trong khoảng một phút | Ưu tiên sau Critical, giữ thứ tự theo đối tượng nếu cần |
| Normal | Trong vài phút | Gom nhóm theo ticket/channel |
| Digest | Theo lịch đã cấu hình | Gộp thành một message thay vì phát từng event |

Đây là SLO nội bộ ví dụ, không phải cam kết từ Slack. Khi limiter buộc phải chờ, metric queue age phải cho biết cảnh báo đang trễ bao lâu. Không gửi dồn toàn bộ backlog khi quota mở lại nếu điều đó lại tạo burst và 429.

## Thiết kế limiter theo workspace và channel

### Hai tầng limiter cần phối hợp

Một thiết kế thực tế dùng ít nhất hai limiter:

1. **Channel limiter:** điều tiết message vào từng channel để duy trì nhịp bền vững.
2. **Workspace/method limiter:** điều tiết tổng request của một method trong workspace theo quota Slack.

Trước khi gửi, worker phải có permit ở cả hai tầng. Nếu lấy permit channel trước rồi chờ workspace lâu, cần tránh giữ permit hoặc slot worker trong thời gian chờ. Có thể dùng scheduler để tính `next_attempt_at` và chỉ lấy việc khi cả hai bucket dự kiến sẵn sàng.

Khóa limiter cần phản ánh đúng phạm vi chia sẻ:

```text
workspace:{workspaceId}:method:chat.postMessage
workspace:{workspaceId}:channel:{channelId}:message-post
```

Nếu một app phục vụ nhiều workspace, mỗi workspace có bucket riêng. Nếu nhiều instance hoặc nhiều service cùng gửi vào một workspace/channel, chúng phải dùng chung bucket hoặc có một dispatcher trung tâm.

### Distributed limiter

Limiter chỉ nằm trong bộ nhớ JVM không đủ cho deployment nhiều replica. Ví dụ 4 pod đều cấu hình một message/giây/channel có thể cùng gửi, tạo tổng 4 message/giây vào một channel.

Có thể dùng Redis với token bucket, leaky bucket hoặc sliding window. Với sliding window, một thao tác nguyên tử cần:

1. Xóa timestamp đã ra khỏi cửa sổ.
2. Đếm số permit đã cấp trong cửa sổ.
3. Nếu còn quota, thêm timestamp mới và cấp permit.
4. Nếu hết quota, trả về thời điểm sớm nhất có thể thử lại.

Không tách `GET` và `SET` thành hai thao tác không nguyên tử vì nhiều worker có thể cùng nhìn thấy quota còn chỗ. Với quota method theo cửa sổ phút, chọn thuật toán phù hợp với quy tắc thực tế thay vì token bucket tùy ý nếu bucket có thể cho phép burst vượt mức Slack chấp nhận.

### Công bằng giữa channel và priority

Một channel có burst lớn không nên chiếm toàn bộ worker và làm các channel khác bị đói. Dùng queue theo workspace/channel hoặc priority lane, rồi scheduler cấp lượt theo weighted fair scheduling hoặc round-robin có trọng số.

Quy tắc ưu tiên cần giữ các nguyên tắc:

- Critical có thể được xử lý trước Normal nhưng vẫn tuân thủ limiter.
- Một channel không được vượt quota để lấy ưu tiên.
- Có quota tối thiểu hoặc fairness cho channel ít traffic.
- Digest và thông báo trùng có thể được gom trước khi chiếm permit.
- Thứ tự message trong cùng incident/thread phải được giữ nếu nội dung phụ thuộc nhau.
- Không tự chuyển cảnh báo sang channel khác để né rate limit.

## Gom nhóm và giảm số request trước khi gửi

Thông lượng tốt nhất thường đạt được bằng cách giảm số message cần gửi, thay vì tăng tốc độ HTTP.

### Deduplication

Nếu cùng một incident phát sinh hàng chục event giống nhau, không nhất thiết gửi hàng chục message. Có thể dùng khóa dedup như `incident_id + notification_type + time_bucket`, sau đó cập nhật message hiện tại hoặc tăng bộ đếm trong digest.

Dedup phải có cửa sổ thời gian và quy tắc nghiệp vụ rõ ràng. Không gộp hai cảnh báo Critical khác nhau chỉ vì chúng có cùng channel hoặc text.

### Coalescing và digest

Với event lặp nhanh như trạng thái queue hoặc health check, có thể gom nhiều thay đổi thành một message định kỳ. Ví dụ 50 lần cảnh báo cùng dịch vụ trong 30 giây có thể trở thành một digest nêu số lần xảy ra, thời gian đầu/cuối và link tới dashboard.

Không gom các event cần hành động độc lập hoặc có yêu cầu audit riêng. Giữ source event IDs trong metadata nội bộ để truy vết các event đã được tổng hợp.

### Update message thay vì post mới

Nếu một cảnh báo đại diện cho trạng thái hiện tại của cùng một đối tượng, có thể cập nhật message gốc bằng `chat.update` khi có `channel` và `ts`, thay vì tạo message mới cho mỗi thay đổi. Tuy nhiên, method update cũng có rate limit riêng và không thay thế limiter của nó. Chỉ cập nhật khi message thuộc app/bot và policy cho phép.

## Xử lý 429 và retry trong mô hình thông lượng

HTTP 429 là tín hiệu Slack đang giới hạn request. Khi nhận 429:

1. Đọc `Retry-After` và tính `next_attempt_at`.
2. Ghi attempt và trạng thái `RETRY_WAIT`.
3. Cập nhật bucket limiter đúng phạm vi method/workspace theo response.
4. Không giữ worker thread ngủ trong thời gian chờ.
5. Đưa delivery về queue và chỉ lấy lại khi cooldown hết.
6. Áp dụng retry budget và dead-letter policy nếu lỗi kéo dài.

Không dùng một giá trị backoff ngắn hơn `Retry-After`. Nếu có exponential backoff/jitter, thời điểm thử lại cuối cùng phải không sớm hơn thời điểm Slack yêu cầu. Với nhiều request cùng bucket, áp dụng cooldown chung để các worker không tiếp tục tạo 429 liên tiếp.

### Phân biệt 429 với `ok:false`

Slack Web API có thể trả HTTP 200 với `ok:false` cho lỗi method như `not_in_channel`, `channel_not_found` hoặc `invalid_blocks`. Đây không phải HTTP 429. Không tăng cooldown toàn workspace cho lỗi cấu hình/permanent này.

Phân loại lỗi tối thiểu:

| Kết quả | Xử lý |
|---|---|
| HTTP 429 | Tôn trọng `Retry-After`, cập nhật rate limiter |
| HTTP 5xx | Retry có giới hạn; đánh giá kết quả unknown nếu side effect có thể đã xảy ra |
| Timeout/connection reset | Đánh dấu `UNKNOWN` khi không biết Slack đã nhận request chưa; đối soát trước retry |
| HTTP 200, `ok:false` permanent | Sửa cấu hình/payload/quyền, không retry vô hạn |
| HTTP 200, `ok:true` | Lưu evidence `channel`/`ts` nếu method cung cấp |

Retry tạo thêm request, do đó phải tính vào offered load. Nếu 20% request cần retry một lần, 100 message nghiệp vụ có thể tạo khoảng 120 HTTP attempts. Capacity planning chỉ đếm business event sẽ đánh giá thấp tải thực tế.

## Ví dụ cấu hình và scheduler Java/Spring

Một cấu hình có thể khai báo giới hạn nội bộ theo workspace/channel:

```yaml
slack:
  throughput:
    channel-messages-per-second: 0.8
    workspace-method:
      chat.postMessage:
        requests-per-minute: ${SLACK_CHAT_POST_MESSAGE_RPM}
    worker:
      max-in-flight: 8
    queue:
      max-age-seconds: 300
```

`0.8 msg/s` là ví dụ cấu hình nội bộ để giữ headroom dưới baseline channel, không phải con số Slack bắt buộc. `SLACK_CHAT_POST_MESSAGE_RPM` phải đến từ quota method đã xác minh cho app/workspace đang chạy; không đặt một con số giả định áp dụng cho mọi app.

### Tách policy khỏi worker

```java
public interface SlackRateLimiter {
    PermitResult acquire(String workspaceId, String channelId, String method);
}

public record PermitResult(
    boolean granted,
    Instant nextAllowedAt
) {}
```

Worker chỉ gọi API khi có permit. Nếu chưa có permit, ghi `nextAttemptAt` và trả message về scheduler; không dùng `Thread.sleep()` trong worker.

```java
public void dispatch(Delivery delivery) {
    PermitResult permit = rateLimiter.acquire(
        delivery.workspaceId(),
        delivery.channelId(),
        "chat.postMessage"
    );

    if (!permit.granted()) {
        deliveryRepository.deferUntil(delivery.id(), permit.nextAllowedAt());
        return;
    }

    slackGateway.postMessage(delivery);
}
```

Ví dụ trên minh họa interface và luồng điều phối. Trong triển khai thật, `acquire` phải lấy permit nguyên tử ở cả channel và workspace/method bucket. Nếu permit thứ nhất đã cấp nhưng permit thứ hai từ chối, cần hoàn tác/thiết kế transaction limiter phù hợp để không tiêu hao quota vô ích. Không dùng implementation in-memory cho nhiều replica.

### Cập nhật limiter từ `Retry-After`

Khi adapter nhận HTTP 429, nó nên trả lỗi có cấu trúc gồm method, workspace, status và thời điểm retry. Rate limiter cập nhật cooldown dùng chung cho bucket bị giới hạn. Tránh chỉ lưu `Retry-After` trên delivery riêng lẻ nếu nhiều delivery cùng bị giới hạn bởi một bucket.

Không log Authorization header hoặc token trong error context. Có thể log workspace ID, method, retry delay, attempt và delivery ID theo chính sách dữ liệu của tổ chức.

## Đo thông lượng thực tế

Theo dõi các metric sau theo workspace, method và channel ở mức cardinality phù hợp:

| Metric | Ý nghĩa |
|---|---|
| `slack_delivery_accepted_total` | Số message Slack xác nhận thành công |
| `slack_delivery_attempt_total` | Tổng số HTTP attempt, gồm retry |
| `slack_delivery_rate_limited_total` | Số phản hồi HTTP 429 |
| `slack_delivery_queue_depth` | Số delivery đang chờ |
| `slack_delivery_queue_oldest_age_seconds` | Tuổi của delivery cũ nhất |
| `slack_delivery_latency_seconds` | Thời gian từ event tới Slack accepted |
| `slack_http_request_duration_seconds` | Latency của từng HTTP request |
| `slack_delivery_unknown_total` | Số delivery chưa rõ Slack đã thực hiện side effect hay chưa |
| `slack_delivery_retry_total` | Số lần retry theo nguyên nhân |
| `slack_limiter_wait_seconds` | Thời gian chờ permit theo bucket |

Không gắn channel ID, delivery ID hoặc message `ts` vào label Prometheus nếu số lượng có thể tăng liên tục. Dùng log có cấu trúc hoặc trace để tra cứu chi tiết; metrics nên dùng nhãn giới hạn như transport, method, result và priority.

### Accepted throughput và attempt throughput

Đo riêng:

- **Attempt throughput:** số request ứng dụng gửi tới Slack mỗi giây.
- **Accepted throughput:** số message/file/schedule được Slack xác nhận thành công mỗi giây theo từng resource type.
- **Business throughput:** số business event được xử lý hoặc tổng hợp thành công mỗi giây.

Attempt throughput cao nhưng accepted throughput thấp thường chỉ ra 429, lỗi quyền, payload lỗi hoặc retry loop. Business throughput có thể thấp hơn accepted throughput nếu mỗi event fan-out nhiều message; cũng có thể cao hơn nếu digest gộp nhiều event vào một message.

## Load test và capacity test

### Bắt đầu bằng mock server

Dùng WireMock hoặc MockWebServer để tạo tải ở HTTP adapter và kiểm tra năng lực của ứng dụng mà không gọi Slack thật. Có thể mô phỏng:

- Response thành công với latency cố định.
- 429 với `Retry-After`.
- 5xx, timeout và connection reset.
- Tốc độ response chậm để quan sát connection pool và queue.
- Tỷ lệ lỗi giả lập để đo retry amplification.

Mock server giúp đo giới hạn nội bộ và xác minh scheduler, nhưng không mô phỏng đầy đủ quota hoặc hành vi Slack. Không dùng kết quả mock để tuyên bố Slack sẽ chấp nhận cùng thông lượng.

### Staging test có kiểm soát

Khi cần xác minh giới hạn thực tế, dùng Slack app/workspace staging với channel thử nghiệm, credential giới hạn quyền và nội dung không nhạy cảm. Tăng tải theo từng bước nhỏ, theo dõi 429 và dừng khi đạt ngưỡng an toàn đã đặt.

Không chạy load test burst lớn trên workspace production. Không dùng nhiều channel thật để né quota hoặc gây nhiễu người dùng. Mục đích là đo behavior trong phạm vi được phép, không tìm cách vượt giới hạn của Slack.

### Các bước kiểm thử năng lực

1. Đo baseline với một channel và một worker.
2. Tăng worker nhưng giữ limiter không đổi để xác nhận throughput không vượt bucket.
3. Tăng số channel trong cùng workspace để quan sát tổng quota method/workspace.
4. Thêm workspace thứ hai để xác minh bucket tách biệt đúng context.
5. Tạo burst đầu vào và đo queue depth, oldest age, drain time.
6. Mô phỏng 429 và xác minh toàn bộ worker cùng bucket tuân thủ `Retry-After`.
7. Mô phỏng timeout sau khi request đã tới server và xác minh `UNKNOWN`/reconciliation.
8. Kiểm tra priority/fairness để channel ít traffic không bị đói.
9. Xác nhận không có duplicate message khi worker restart hoặc retry.

## Quy trình vận hành khi thông lượng vượt tải

Khi queue tăng hoặc 429 tăng, hãy kiểm tra theo thứ tự:

1. Xác định workspace, method và channel đang chịu tải.
2. So sánh arrival rate với accepted throughput và attempt throughput.
3. Kiểm tra `Retry-After` và limiter cooldown.
4. Xác định channel nóng do fan-out, duplicate event hoặc alert storm.
5. Kiểm tra queue age, retry amplification và worker saturation.
6. Áp dụng dedup/coalescing/digest hoặc giảm tần suất cho notification ít ưu tiên.
7. Giữ Critical trong queue ưu tiên nhưng không vượt quota.
8. Đánh giá backlog drain time và thông báo SLA bị ảnh hưởng.
9. Sau khi tải giảm, drain từ từ để không tạo burst thứ hai.

Không tăng worker count ngay khi thấy queue dài. Nếu bottleneck là Slack quota, tăng worker chỉ làm nhiều request cùng chờ hoặc bị 429. Chỉ tăng worker khi metric chứng minh bottleneck nằm ở năng lực ứng dụng và còn quota Slack.

## Checklist trước khi phát hành

- [ ] Arrival rate được tính từ business event nhân với fan-out message trung bình.
- [ ] Lưu lượng được phân tích theo workspace và channel.
- [ ] Channel limiter dùng baseline bảo thủ khoảng một message/giây/channel cho planning và xác minh tài liệu hiện hành.
- [ ] Workspace/method quota được lấy theo đúng method, app distribution và chính sách Slack hiện tại.
- [ ] Nhiều replica chia sẻ distributed limiter; không chỉ dùng bộ đếm trong JVM.
- [ ] HTTP 429 cập nhật cooldown theo bucket và tuân thủ `Retry-After`.
- [ ] `ok:false` được phân biệt với HTTP 429.
- [ ] Retry attempts được tính vào offered load và có retry budget.
- [ ] Queue có priority/fairness, dedup và coalescing phù hợp.
- [ ] Có công thức/ước lượng backlog và thời gian drain theo arrival/accepted rate.
- [ ] Có metric accepted throughput, attempt throughput, queue age, 429 và unknown.
- [ ] Không dùng ID có cardinality cao làm metric label.
- [ ] Load test chính dùng mock server; staging test được giới hạn và tách riêng.
- [ ] Không load test gây nhiễu workspace production hoặc tìm cách vượt quota Slack.
- [ ] Runbook chỉ rõ cách giảm tải và drain backlog an toàn.

## Kết luận

Ước lượng thông lượng Slack cần kết hợp giới hạn đăng message theo channel, rate limit theo method/workspace và năng lực xử lý của ứng dụng. Dùng khoảng một message mỗi giây mỗi channel làm baseline lập kế hoạch bảo thủ cho message posting, nhưng phải xác minh quota method/app/workspace từ tài liệu và response Slack hiện hành; không coi burst là thông lượng bền vững. Tính tổng message từ event rate và fan-out, lấy giới hạn nhỏ nhất làm trần, rồi ước lượng queue/backlog bằng arrival rate và accepted rate. Trong Java/Spring, phối hợp channel limiter với workspace/method limiter dùng chung giữa các replica, tuân thủ `Retry-After`, gom nhóm sự kiện và đo riêng attempt throughput với accepted throughput. Load test bằng mock server trước, sau đó chỉ xác minh trên workspace staging có kiểm soát.
