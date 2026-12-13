# Backpressure khi tốc độ phát sinh vượt khả năng gửi

Ứng dụng có thể tạo ra thông báo Slack nhanh hơn tốc độ Slack cho phép nhận hoặc nhanh hơn năng lực xử lý của sender. Nếu tiếp tục nhận mọi event và đẩy vào một queue không giới hạn, backlog sẽ tăng liên tục, độ trễ gửi kéo dài, bộ nhớ hoặc database cạn dần và những cảnh báo quan trọng có thể đến sau khi chúng đã hết giá trị. Backpressure là cơ chế điều chỉnh tốc độ nhận và xử lý công việc theo năng lực thực tế của hệ thống.

Với ứng dụng Java/Spring, backpressure cần phối hợp producer, outbox hoặc message broker, scheduler, rate limiter và worker gửi Slack. Hệ thống phải biết khi nào cần làm chậm producer, tạm dừng consumer, từ chối event mới, gộp thông báo lặp hoặc bỏ thông báo đã hết hạn. Mục tiêu là giữ queue hữu hạn, bảo toàn cảnh báo quan trọng và phục hồi có kiểm soát khi tải giảm.

```mermaid
flowchart TD
    A[Event phat sinh] --> B[Admission control]
    B -->|Chap nhan| C[Outbox / durable queue]
    B -->|Qua tai| D[Backpressure policy]
    D --> E[Lam cham producer]
    D --> F[Coalesce / digest]
    D --> G[Reject / suppress co ly do]
    C --> H[Scheduler va rate limiter]
    H --> I[Slack sender workers]
    I --> J[Slack API / Webhook]
    J --> K[Delivery result]
    K -->|Thanh cong| L[ACK va cap nhat trang thai]
    K -->|429 / loi tam thoi| M[Cooldown va retry co lich]
    M --> C
    H --> N[Queue depth, age, throughput]
    N --> B
```

## 1. Backpressure là gì?

Backpressure là tín hiệu từ thành phần xử lý phía sau để điều chỉnh tốc độ đưa công việc vào hệ thống. Khi sender chỉ có thể gửi một lượng thông báo nhất định mỗi giây, producer không thể tiếp tục tạo delivery vô hạn mà không có chính sách điều tiết.

Trong luồng Slack, tốc độ có thể bị giới hạn bởi nhiều yếu tố:

- Rate limit của Slack theo method, workspace hoặc channel.
- Thời gian phản hồi của Slack API hoặc upload service.
- Số worker và connection pool mà ứng dụng cho phép chạy đồng thời.
- Khả năng đọc/ghi outbox, database hoặc message broker.
- Chính sách ưu tiên, thời hạn hữu ích và dung lượng queue.
- Các lỗi 429, 5xx hoặc sự cố mạng làm giảm tốc độ gửi thực tế.

Backpressure không đồng nghĩa với rate limiting. Rate limiter kiểm soát tốc độ request đi ra theo một policy. Backpressure điều chỉnh cả luồng công việc đầu vào và lượng công việc đang chờ để không vượt năng lực xử lý. Một sender có rate limiter đúng vẫn có thể bị quá tải nếu producer tạo event nhanh hơn nhiều so với tốc độ limiter cho phép.

## 2. Nhận biết khi nào hệ thống bị quá tải

Đặt:

- `λ` (lambda): tốc độ delivery mới được tạo, tính bằng delivery/giây.
- `μ` (mu): tốc độ delivery sender xử lý thành công hoặc kết thúc theo policy, tính bằng delivery/giây.
- `B`: số delivery đang chờ trong queue.

Nếu `λ` lớn hơn `μ` trong một khoảng thời gian, backlog tăng gần bằng chênh lệch giữa hai tốc độ:

\[
\frac{dB}{dt} \approx \lambda - \mu \quad \text{khi } \lambda > \mu
\]

Nếu tải đầu vào trung bình tiếp tục cao hơn năng lực xử lý, queue sẽ tăng mãi. Tăng số thread hoặc thêm replica không giải quyết được nút thắt nếu `μ` đã bị giới hạn bởi quota Slack dùng chung.

Ví dụ, ứng dụng phát sinh 120 delivery/giây trong khi sender chỉ xử lý được 60 delivery/giây. Trong 5 phút, backlog tăng xấp xỉ:

\[
(120 - 60) \times 300 = 18.000\text{ delivery}
\]

Khi tải trở về 20 delivery/giây và sender vẫn xử lý 60 delivery/giây, tốc độ giảm backlog là 40 delivery/giây. Thời gian để xử lý hết 18.000 delivery, nếu không có thêm sự cố, xấp xỉ:

\[
\frac{18.000}{60 - 20} = 450\text{ giây}
\]

Đó là 7 phút 30 giây sau khi đợt tăng tải kết thúc. Nếu sender chỉ xử lý được 20 delivery/giây trong khi producer vẫn tạo 20 delivery/giây, backlog không giảm.

Các dấu hiệu nên theo dõi:

- Queue depth tăng liên tục trong nhiều khoảng đo.
- Tuổi của delivery cũ nhất tăng, dù worker vẫn hoạt động.
- Tốc độ enqueue cao hơn tốc độ dequeue hoặc hoàn tất.
- Tỷ lệ HTTP 429 tăng hoặc cooldown kéo dài.
- Số delivery hết hạn, bị coalesce hoặc bị từ chối tăng.
- Database outbox, broker storage hoặc executor queue tiến gần giới hạn.
- Độ trễ từ lúc event phát sinh tới lúc Slack nhận message vượt SLO.

Không chỉ nhìn queue depth. Một queue có 5.000 event mới có thể ít rủi ro hơn queue có 500 event đã chờ hàng giờ. Queue age và xu hướng tăng backlog thường cho biết tác động tới người nhận rõ hơn.

## 3. Queue hữu hạn và bài toán dung lượng

Queue hữu hạn là lớp bảo vệ cơ bản. Nếu không có giới hạn, tải đột biến có thể chuyển thành áp lực bộ nhớ, storage hoặc thời gian xử lý mà không có điểm dừng rõ ràng.

Dung lượng queue cần dựa trên:

- Mức burst cần hấp thụ.
- Tốc độ xử lý tối đa thực tế của sender.
- Thời gian chờ tối đa mà thông báo vẫn còn hữu ích.
- Dung lượng lưu trữ có thể dành cho outbox/broker.
- Tỷ lệ event có thể gộp, digest hoặc loại bỏ khi quá tải.
- Mức ưu tiên và yêu cầu không mất của từng loại thông báo.

Nếu tốc độ phát sinh đột biến là `λ_peak`, năng lực gửi là `μ` và burst kéo dài `T` giây, lượng backlog phát sinh gần đúng là:

\[
B_{burst} = \max(0, \lambda_{peak} - \mu) \times T
\]

Đây là ước lượng ban đầu, chưa tính retry, fan-out nhiều recipient, thời gian xử lý biến động hoặc backlog đã có trước burst. Cần dùng dữ liệu đo thực tế và cộng phần dự phòng phù hợp.

Độ trễ chờ gần đúng khi queue có `B` delivery và sender xử lý `μ` delivery/giây, trong trường hợp không có event mới chen vào, là:

\[
W_{queue} \approx \frac{B}{\mu}
\]

Nếu event mới tiếp tục đến với tốc độ `λ` nhỏ hơn `μ`, tốc độ làm rỗng backlog là `μ - λ`; thời gian drain gần đúng là `B/(μ-λ)`. Khi `λ` lớn hơn hoặc bằng `μ`, không thể kỳ vọng queue tự giảm.

Không đặt queue capacity quá lớn chỉ để tránh từ chối. Queue rất lớn có thể khiến thông báo chờ lâu tới mức không còn giá trị, đồng thời trì hoãn việc phát hiện quá tải. Hãy chọn giới hạn theo cả storage lẫn tuổi tối đa của delivery.

## 4. Phân biệt queue trong bộ nhớ và queue bền vững

Queue trong bộ nhớ phù hợp với công việc ngắn, có thể tạo lại và không yêu cầu bảo đảm giao nhận. Nó không phù hợp làm nơi lưu duy nhất cho cảnh báo quan trọng vì process restart hoặc bị kill sẽ làm mất phần tử chưa xử lý.

| Loại queue | Ưu điểm | Giới hạn và cách dùng |
|---|---|---|
| `ThreadPoolTaskExecutor` với queue hữu hạn | Đơn giản, điều tiết task trong một JVM | Không bền vững; chỉ dùng làm worker execution queue hoặc cho tác vụ có thể tạo lại |
| Database outbox | Lưu bền vững cùng transaction nghiệp vụ | Cần index, cleanup, claim/lease và kiểm soát tốc độ polling |
| Message broker | Hỗ trợ buffer, consumer pause, prefetch và phân phối worker | Cần cấu hình retention, ACK, retry và DLQ theo broker cụ thể |
| Redis queue/stream | Độ trễ thấp và có thể phối hợp worker | Cần thiết kế persistence, retention, consumer recovery và giới hạn dung lượng |

Với thông báo cần truy vết, nên ghi delivery vào outbox hoặc broker trước khi trả lời producer rằng hệ thống đã nhận trách nhiệm gửi. Executor trong JVM chỉ nên chạy worker đã lấy công việc từ nguồn bền vững; nếu executor từ chối task, delivery vẫn phải ở trạng thái chờ để worker khác lấy lại.

Không ACK broker hoặc đánh dấu outbox hoàn tất chỉ vì task đã được đưa vào executor. Chỉ cập nhật trạng thái theo kết quả xử lý thực tế và semantics của hệ thống. Nếu request tới Slack timeout sau khi có thể đã được gửi, lưu trạng thái `UNKNOWN` để đối soát thay vì kết luận chắc chắn thất bại.

## 5. Các chiến lược backpressure

Không có một chiến lược phù hợp cho mọi event. Chọn cách phản hồi theo khả năng trì hoãn, mức độ quan trọng và yêu cầu không mất dữ liệu.

| Chiến lược | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Làm chậm producer | Giảm tốc độ phát event hoặc yêu cầu caller thử lại sau | Producer có thể điều chỉnh tốc độ |
| Pause consumer | Ngừng lấy message mới từ broker, xử lý backlog hiện tại | Luồng bất đồng bộ có broker hỗ trợ pause/resume |
| Bounded queue + reject | Từ chối nhận thêm khi queue đầy | Công việc có thể retry từ caller hoặc nguồn phát |
| Coalescing | Gộp nhiều event cùng đối tượng thành trạng thái mới nhất | Event lặp hoặc chỉ phản ánh trạng thái hiện tại |
| Digest/batching | Gom nhiều thông tin thành một thông báo định kỳ | Thông tin ít khẩn cấp, có thể trì hoãn |
| Sampling | Chỉ giữ một phần event lặp theo quy tắc | Telemetry hoặc sự kiện tần suất rất cao |
| TTL/suppress | Bỏ event đã hết thời hạn hữu ích | Trạng thái cũ không còn hành động được |
| Priority scheduling | Dành năng lực cho cảnh báo quan trọng | Có nhiều cấp độ nghiêm trọng |

Có thể kết hợp nhiều chiến lược. Ví dụ, pause consumer khi queue vượt ngưỡng cao, coalesce alert lặp trong thời gian quá tải, đồng thời giữ một phần năng lực cho cảnh báo critical.

## 6. Làm chậm producer và admission control

Admission control quyết định một event có được nhận vào hệ thống gửi hay không. Quyết định nên diễn ra trước khi tạo thêm delivery tốn tài nguyên.

Một event có thể được phân loại theo:

- Mức độ: critical, high, normal hoặc informational.
- Loại: trạng thái incident, cảnh báo lặp, audit, digest hoặc cập nhật tiến độ.
- Recipient/workspace/channel đích.
- Thời hạn hữu ích (`expiresAt`).
- Khả năng gộp với event khác.
- Yêu cầu không mất hoặc yêu cầu giao trong thời gian nhất định.

Với API đồng bộ, nếu hệ thống chưa lưu bền vững event và đang quá tải, có thể trả HTTP `429 Too Many Requests` hoặc `503 Service Unavailable` cùng `Retry-After` để caller giảm tốc và thử lại. Chỉ dùng HTTP `202 Accepted` khi event đã được lưu bền vững và ứng dụng thực sự nhận trách nhiệm xử lý sau đó.

Không trả `202` chỉ vì event đã vào một executor queue trong bộ nhớ. Nếu process dừng ngay sau response, caller nghĩ đã giao thành công trong khi event bị mất. Nếu dùng outbox, ghi event/outbox trong transaction rồi mới trả `202`.

Ví dụ response khi chưa thể nhận thêm:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Type: application/json

{
  "code": "NOTIFICATION_CAPACITY_EXCEEDED",
  "message": "Hệ thống thông báo đang quá tải. Vui lòng thử lại sau."
}
```

`Retry-After` ở ví dụ là chính sách của API nội bộ. Không nhầm nó với header Slack trả về khi Slack rate limit request gửi đi. Khi caller retry, dùng idempotency key để không tạo nhiều delivery cho cùng một event.

## 7. Pause và resume consumer từ broker

Với message broker, consumer có thể giảm tốc độ lấy message hoặc tạm pause khi hệ thống phía sau không còn capacity. Điều này giúp backlog nằm ở broker thay vì bị kéo vào bộ nhớ của ứng dụng.

Các cách điều tiết thường gặp:

- Giảm prefetch hoặc số message đang in-flight.
- Giảm concurrency của listener container.
- Pause partition/consumer khi queue nội bộ vượt ngưỡng.
- Resume khi backlog giảm dưới ngưỡng thấp hơn.
- Chỉ ACK sau khi delivery đã được lưu hoặc xử lý theo semantics đã chọn.

Nên dùng hai ngưỡng khác nhau để tránh bật/tắt liên tục:

| Trạng thái | Ví dụ ngưỡng | Hành động |
|---|---:|---|
| Normal | Backlog dưới 60% capacity | Nhận và xử lý theo policy bình thường |
| High watermark | Backlog đạt 80% capacity | Pause hoặc giảm consumer intake |
| Low watermark | Backlog giảm dưới 50% capacity | Resume từ từ |
| Critical | Backlog đạt 95% hoặc storage gần đầy | Dừng nhận event không thiết yếu, phát cảnh báo vận hành |

Các tỷ lệ trên chỉ là ví dụ. Chọn ngưỡng dựa trên dung lượng, queue age và thời gian drain. Khoảng cách giữa high và low watermark tạo hysteresis, giúp hệ thống không dao động liên tục quanh một ngưỡng.

Ví dụ pseudo-code điều phối consumer:

```java
public void evaluateIntake(QueueSnapshot snapshot) {
    if (snapshot.depthRatio() >= 0.80 || snapshot.oldestAge().toMinutes() >= 5) {
        consumerController.pause();
        return;
    }

    if (snapshot.depthRatio() <= 0.50 && snapshot.oldestAge().toMinutes() < 2) {
        consumerController.resumeGradually();
    }
}
```

Đây là logic minh họa; `QueueSnapshot` và `consumerController` là abstraction nội bộ. Với Kafka, RabbitMQ hoặc broker khác, dùng API pause/resume và semantics ACK của đúng client/container. Không gọi pause/resume liên tục từ từng worker; nên có một controller điều phối theo snapshot tổng hợp.

## 8. Bounded executor và xử lý khi queue đầy

Trong Spring, `ThreadPoolTaskExecutor` cần queue capacity hữu hạn. Khi queue đầy và mọi thread đã bận, executor phải từ chối task theo một policy rõ ràng.

Ví dụ cấu hình:

```java
@Configuration
public class NotificationExecutorConfig {
    @Bean("notificationExecutor")
    public ThreadPoolTaskExecutor notificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("notification-");
        executor.setRejectedExecutionHandler(new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }
}
```

`AbortPolicy` làm rõ việc submit không được chấp nhận bằng exception. Nếu công việc đã nằm trong outbox, worker scheduler có thể tiếp tục lấy lại sau; không đánh dấu delivery thành công chỉ vì producer đã gọi `execute`. Nếu event chỉ tồn tại trong memory, cần có chính sách trả lỗi cho caller hoặc lưu bền vững trước khi submit.

`CallerRunsPolicy` có thể tạo backpressure bằng cách buộc thread submit thực hiện task. Tuy nhiên, nếu submit đến từ HTTP request thread, request có thể bị giữ lâu trong lúc gọi Slack và làm cạn thread phục vụ web. Chỉ dùng khi producer thread được phép chạy công việc đồng bộ, có timeout rõ và không gây nghẽn một pool quan trọng khác.

Không dùng queue không giới hạn như `new LinkedBlockingQueue<>()` cho notification sender. Khi tải tăng kéo dài, queue chỉ trì hoãn thời điểm cạn bộ nhớ và làm tuổi thông báo tăng lên.

## 9. Coalescing: gộp event lặp thành trạng thái mới nhất

Nhiều hệ thống phát ra hàng trăm event giống nhau cho cùng một đối tượng. Ví dụ, một service phát cảnh báo “queue lag cao” mỗi giây trong 10 phút. Gửi từng event sẽ tạo 600 message nhưng người trực thường chỉ cần biết tình trạng hiện tại và thời điểm bắt đầu.

Coalescing gom event theo khóa nghiệp vụ, ví dụ:

```text
workspaceKey + serviceName + environment + alertType + recipientKey
```

Khi có event mới cùng khóa trong cửa sổ gộp, cập nhật bản ghi đang chờ thay vì tạo thêm message. Payload cuối có thể chứa:

- Trạng thái mới nhất.
- Thời điểm bắt đầu và thời điểm cập nhật gần nhất.
- Số lần lặp hoặc số event đã gộp.
- Giá trị cao nhất/thấp nhất nếu metric đó có ý nghĩa.
- Liên kết tới dashboard hoặc log chi tiết.

Không coalesce mọi loại event. Sự kiện chuyển trạng thái quan trọng như “payment failed” rồi “payment recovered” có thể cần giữ cả hai mốc, vì chỉ giữ trạng thái mới nhất sẽ xóa mất lịch sử cần thiết. Chỉ gộp khi semantics cho phép và giữ đủ thông tin để người nhận hiểu diễn biến.

Ví dụ bản ghi coalescing:

| Trường | Giá trị minh họa |
|---|---|
| `coalesce_key` | `prod:checkout:queue-lag:ops` |
| `first_seen_at` | `10:00:00` |
| `last_seen_at` | `10:09:59` |
| `occurrence_count` | `600` |
| `latest_value` | `12.500 queued jobs` |
| `max_value` | `18.200 queued jobs` |
| `status` | `OPEN` |

Khi cửa sổ gộp kết thúc hoặc cần gửi ngay theo severity, formatter tạo một thông báo tóm tắt duy nhất. Sau đó, bản ghi mở lại cửa sổ mới hoặc cập nhật message gốc bằng Web API nếu nghiệp vụ và quyền cho phép.

## 10. Digest, batching và sampling

Digest gom nhiều thông tin ít khẩn cấp vào một message theo chu kỳ hoặc khi đủ số lượng. Ví dụ, thay vì gửi từng event “job hoàn tất”, hệ thống có thể gửi báo cáo 5 phút gồm số job thành công, thất bại và các ID cần chú ý.

Batching có thể giảm số message nhưng cần giữ giới hạn Block Kit và độ dài text. Nếu danh sách quá dài, chia trang hoặc đưa chi tiết vào dashboard. Một digest cần có khoảng thời gian, tổng số event và quy tắc chọn nội dung; không âm thầm bỏ mất các event lỗi quan trọng.

Sampling chỉ phù hợp với sự kiện có thể giảm mật độ mà không làm mất tín hiệu quan trọng, chẳng hạn telemetry lặp hoặc thông tin debug. Không sampling cảnh báo critical hoặc các sự kiện cần audit đầy đủ. Nếu sampling, ghi nhận số event bị bỏ qua và tỷ lệ lấy mẫu để người vận hành hiểu dữ liệu trong Slack không phải toàn bộ event gốc.

| Loại event | Chính sách khi quá tải |
|---|---|
| Critical incident | Giữ riêng, ưu tiên cao, không coalesce nếu làm mất chuyển trạng thái quan trọng |
| High severity lặp lại | Gộp theo incident/service và giữ occurrence count |
| Normal operational alert | Coalesce hoặc digest trong cửa sổ ngắn |
| Informational event | Digest hoặc sampling theo policy |
| Debug/telemetry | Sampling hoặc suppress khi queue vượt ngưỡng |
| Event đã hết hạn | Suppress có lý do và audit |

## 11. Ưu tiên và công bằng giữa các channel

Một channel có thể tạo lượng event lớn và chiếm hết năng lực sender. Queue toàn cục FIFO có nguy cơ khiến cảnh báo ở channel khác phải chờ phía sau một lượng lớn thông báo ít quan trọng.

Nên phân vùng queue theo workspace, channel hoặc priority, sau đó dùng scheduler công bằng:

- Dành một phần capacity cho critical/high để thông tin khẩn cấp không bị lấn át.
- Dùng weighted round-robin giữa các nhóm recipient.
- Giới hạn số delivery đồng thời cho từng channel.
- Không để một tenant/workspace chiếm toàn bộ worker pool.
- Dùng age-based promotion có giới hạn cho event normal đã chờ lâu.
- Áp dụng rate limit Slack trước khi gửi; priority không được phép vượt quota.

Ví dụ phân bổ nội bộ có thể dành 50% lượt gửi cho critical/high, 35% cho normal và 15% cho digest/informational. Đây là policy nội bộ, không phải quota Slack. Nếu nhóm critical không có việc, scheduler có thể cho nhóm khác dùng capacity nhàn rỗi; khi critical xuất hiện, nó được ưu tiên ở lượt tiếp theo nhưng vẫn tuân thủ limiter.

Tránh starvation: nếu normal luôn bị ưu tiên thấp và critical liên tục đến, normal có thể không bao giờ được gửi. Có thể đặt thời gian chờ tối đa, age promotion hoặc quota tối thiểu cho nhóm ít ưu tiên. Với event đã quá hạn, suppress thay vì gửi một cảnh báo cũ chỉ để đáp ứng fairness.

## 12. Backpressure theo từng workspace và channel

Không nên áp dụng một queue hoặc ngưỡng chung cho mọi workspace nếu lưu lượng và quota khác nhau. Mỗi delivery nên mang `workspaceKey`, `recipientKey`, `channelId`, method/transport, priority và expiry.

Scheduler có thể tính backlog theo các chiều:

- Workspace: phát hiện một workspace đang chiếm capacity.
- Channel: ngăn một channel nóng làm chậm channel khác.
- Priority: bảo vệ cảnh báo quan trọng.
- Method/transport: phân biệt `chat.postMessage`, method đọc, Incoming Webhooks và upload file.
- Age: ưu tiên delivery còn giá trị và đã chờ lâu.

Rate limiter và backpressure phải phối hợp. Limiter quyết định một request có được gửi ở thời điểm hiện tại không; backpressure quyết định có nên tiếp tục nhận thêm delivery, pause producer hay chuyển event sang digest. Nếu limiter từ chối, không nên giữ worker trong `Thread.sleep`; lưu `nextAttemptAt` rồi trả worker về pool.

Với HTTP 429, cập nhật cooldown theo đúng phạm vi Slack đã áp dụng và đọc `Retry-After`. Không tự giả định tất cả channel trong workspace cùng bị giới hạn nếu response/policy chỉ cho thấy phạm vi khác; khi không xác định được phạm vi, chọn cách điều tiết bảo thủ theo policy của sender.

## 13. TTL và suppress thông báo đã hết giá trị

Không phải event nào cũng nên được gửi dù đã chờ lâu. Một thông báo “worker đang khởi động” có thể không còn hữu ích khi worker đã chạy ổn định; cảnh báo “deploy đang diễn ra” có thể lỗi thời sau khi deploy kết thúc.

Mỗi loại notification có thể đặt `expiresAt` hoặc `maxAge`. Trước khi gửi, worker kiểm tra event còn hợp lệ không. Nếu đã hết hạn:

1. Chuyển delivery sang `SUPPRESSED` hoặc trạng thái tương đương.
2. Lưu reason code như `EXPIRED_BEFORE_SEND`.
3. Ghi metric số event hết hạn.
4. Không gọi Slack và không retry.

Không suppress một incident chỉ vì queue chậm nếu incident vẫn đang mở và người trực cần biết. TTL phải gắn với ý nghĩa nghiệp vụ, severity và quy trình escalation. Với cảnh báo critical, có thể gửi thông báo tóm tắt tình trạng hiện tại thay vì phát lại toàn bộ event cũ.

Ví dụ delivery envelope:

```java
public record NotificationDelivery(
    String deliveryId,
    String eventId,
    String workspaceKey,
    String recipientKey,
    String channelId,
    String priority,
    java.time.Instant createdAt,
    java.time.Instant expiresAt,
    String coalesceKey
) {}
```

Envelope giữ metadata để scheduler đưa ra quyết định. Không đưa token hoặc webhook URL vào delivery. Secret được tra ở sender theo workspace/recipient đã xác thực.

## 14. Admission policy trong Java/Spring

Nên tách quyết định nhận event khỏi code gửi Slack. Một policy có thể trả về `ACCEPT`, `COALESCE`, `DEFER`, `REJECT` hoặc `SUPPRESS`.

Ví dụ mô hình:

```java
public enum AdmissionAction {
    ACCEPT,
    COALESCE,
    DEFER,
    REJECT,
    SUPPRESS
}

public record AdmissionDecision(
    AdmissionAction action,
    String reasonCode,
    java.time.Instant retryAt
) {}
```

Một ingress service có thể thực hiện policy trước khi lưu delivery:

```java
@Service
public class NotificationIngressService {
    private final AdmissionPolicy admissionPolicy;
    private final NotificationOutbox outbox;
    private final NotificationCoalescer coalescer;

    public AdmissionResult accept(NotificationEvent event) {
        AdmissionDecision decision = admissionPolicy.evaluate(event);

        return switch (decision.action()) {
            case ACCEPT -> {
                outbox.append(event);
                yield AdmissionResult.accepted(event.eventId());
            }
            case COALESCE -> {
                coalescer.merge(event);
                yield AdmissionResult.coalesced(event.eventId());
            }
            case DEFER -> AdmissionResult.deferred(decision.retryAt());
            case REJECT -> AdmissionResult.rejected(decision.reasonCode());
            case SUPPRESS -> {
                outbox.recordSuppressed(event, decision.reasonCode());
                yield AdmissionResult.suppressed(event.eventId());
            }
        };
    }
}
```

Đây là ví dụ kiến trúc; `AdmissionPolicy`, `NotificationOutbox`, `NotificationCoalescer` và `AdmissionResult` là abstraction nội bộ. Trong production, việc append outbox và ghi trạng thái nghiệp vụ cần transaction phù hợp. Nếu trả `accepted`, chỉ trả sau khi dữ liệu đã được lưu bền vững.

Không dùng `REJECT` cho event quan trọng mà producer không có cơ chế retry hoặc lưu lại. Nếu không thể từ chối an toàn, hãy ghi vào outbox/broker có dung lượng dự phòng hoặc áp dụng một quy trình degraded mode đã định nghĩa trước.

## 15. Điều chỉnh tốc độ consumer theo năng lực gửi

Worker không nên xử lý message nhanh hơn mức limiter cho phép rồi giữ hàng nghìn future đang chờ. Consumer có thể điều chỉnh số message lấy về dựa trên:

- Số request Slack đang in-flight.
- Permit hiện có trong rate limiter.
- Queue age và backlog theo priority.
- Tỷ lệ 429 và thời gian cooldown.
- Latency API và số lỗi mạng/5xx.
- Dung lượng queue nội bộ và executor.

Nếu limiter thường xuyên từ chối, giảm consumer concurrency hoặc để scheduler chỉ lấy delivery gần tới lượt gửi. Nếu response Slack chậm nhưng không bị rate limit, giới hạn concurrency và connection pool để không mở quá nhiều request đồng thời. Nếu 429 tăng, không scale worker để “đẩy nhanh” vì quota không tăng theo số replica.

Có thể dùng adaptive concurrency: tăng nhẹ số request đồng thời khi latency và lỗi thấp; giảm khi latency, 429 hoặc timeout tăng. Điều chỉnh phải có biên min/max, thời gian ổn định và hysteresis để tránh dao động. Rate limiter vẫn là ranh giới cứng cho tốc độ request; adaptive concurrency chỉ điều chỉnh lượng công việc đang chạy.

## 16. Phục hồi sau khi hết quá tải

Khi Slack hoặc hệ thống nội bộ phục hồi, không giải phóng toàn bộ backlog cùng lúc. Một đợt replay lớn có thể tạo burst mới và tiếp tục nhận 429.

Quy trình phục hồi nên:

1. Xác nhận nguyên nhân gây backlog đã được xử lý.
2. Kiểm tra limiter, cooldown và response Slack gần nhất.
3. Resume consumer theo từng bước hoặc tăng concurrency từ từ.
4. Giữ rate limit theo workspace/channel trong suốt quá trình drain.
5. Ưu tiên event còn hạn và có severity cao.
6. Coalesce/digest những event lặp đã tích tụ.
7. Suppress event đã hết hạn theo policy.
8. Theo dõi queue age và drain ETA; dừng tăng tốc nếu 429 hoặc latency tăng lại.

Không thay đổi đồng thời nhiều biến như worker count, limiter rate, batch size và priority weight mà không theo dõi. Thay từng nhóm có kiểm soát để biết yếu tố nào cải thiện hoặc làm xấu tình hình.

## 17. Autoscaling có giúp giải quyết backpressure không?

Autoscaling hữu ích khi nút thắt là CPU, xử lý format, truy vấn database hoặc một công đoạn nội bộ có thể chạy song song. Nếu nút thắt là rate limit Slack theo workspace/channel, tăng replica không làm tăng quota. Các replica mới chỉ chia sẻ cùng giới hạn và có thể làm tăng số request cạnh tranh.

Trước khi scale, xác định bottleneck:

| Dấu hiệu | Hướng xử lý |
|---|---|
| CPU cao, queue tăng, limiter còn permit | Có thể tăng worker/replica nếu storage và downstream còn capacity |
| Nhiều HTTP 429, CPU thấp | Giữ hoặc giảm concurrency; cải thiện queue scheduling/coalescing |
| Database outbox chậm | Tối ưu index, batch claim, connection pool hoặc storage capacity |
| HTTP latency cao, nhiều request in-flight | Giới hạn concurrency, timeout và điều tra downstream |
| Một channel chiếm backlog | Partition/fair scheduling và coalesce theo channel |
| Nhiều event lặp cùng khóa | Coalescing, digest hoặc dedup trước khi tạo delivery |

Autoscaler có thể dựa trên queue age, backlog và throughput, nhưng không nên chỉ dựa vào CPU. Nếu queue tăng do Slack rate limit, scale-out có thể làm tình hình phức tạp hơn. Giữ distributed limiter dùng chung giữa các replica và giới hạn tổng concurrency.

## 18. Monitoring và cảnh báo backpressure

Để điều khiển backpressure, cần đo cả tốc độ đầu vào lẫn tốc độ hoàn tất.

Metric nên có:

- `notifications_ingested_total`: tổng event được nhận.
- `notifications_dispatched_total`: tổng delivery được worker lấy xử lý.
- `notifications_sent_total`: tổng delivery Slack xác nhận thành công.
- `notifications_deferred_total`: số event bị trì hoãn do capacity hoặc rate limit.
- `notifications_rejected_total`: số event bị từ chối ở admission control.
- `notifications_coalesced_total`: số event được gộp.
- `notifications_suppressed_total`: số event hết hạn hoặc bị loại theo policy.
- Queue depth và oldest message age theo workspace/priority.
- Tốc độ enqueue/dequeue và ước tính drain ETA.
- HTTP 429, 5xx, timeout và latency theo method/transport.
- Tỷ lệ worker busy, executor queue utilization và broker in-flight count.

Đừng chỉ alert khi queue depth vượt một con số cố định. Alert nên kết hợp độ sâu, tuổi delivery cũ nhất, xu hướng backlog và thời gian drain. Ví dụ, queue depth cao nhưng đang giảm nhanh có thể ít nghiêm trọng hơn queue nhỏ nhưng oldest age liên tục tăng.

Giữ metric label ở mức cardinality thấp như workspace tier, priority, method và transport. Không dùng event ID, channel ID, recipient ID hoặc message text làm label. Chi tiết từng delivery nên nằm trong log/trace có kiểm soát.

Ví dụ log backpressure:

```json
{
  "event": "notification_backpressure_activated",
  "workspaceKey": "production",
  "priority": "normal",
  "queueDepth": 8400,
  "queueCapacity": 10000,
  "oldestAgeSeconds": 312,
  "ingestRatePerSecond": 75,
  "sendRatePerSecond": 42,
  "action": "PAUSE_CONSUMER"
}
```

Các giá trị chỉ minh họa. Không ghi token, webhook URL, upload URL hoặc raw payload vào log.

## 19. Kiểm thử backpressure và overload

Kiểm thử cần chứng minh hệ thống giữ được giới hạn tài nguyên và bảo toàn hành vi nghiệp vụ khi tốc độ event vượt năng lực gửi.

**Burst test:** tạo tải lớn hơn `μ` trong thời gian ngắn; xác nhận queue tăng nhưng không vượt capacity, worker vẫn hoạt động và event quan trọng không bị loại.

**Sustained overload test:** giữ `λ > μ` đủ lâu; xác nhận producer bị làm chậm/từ chối hoặc event ít quan trọng được gộp/suppress theo policy. Không để memory hoặc storage tăng vô hạn.

**Recovery test:** đưa `λ` xuống dưới `μ`; xác nhận queue giảm và scheduler không tạo burst khi drain.

**Priority test:** tạo backlog normal lớn rồi phát event critical; xác nhận critical được xử lý trong giới hạn policy mà không phá rate limit Slack.

**Coalescing test:** phát nhiều event cùng khóa; xác nhận số delivery giảm, occurrence count đúng và các chuyển trạng thái quan trọng không bị mất.

**TTL test:** để delivery chờ quá `expiresAt`; xác nhận event được suppress có reason code và không gọi Slack.

**Broker pause/resume test:** queue vượt high watermark thì consumer pause; backlog giảm dưới low watermark thì resume từ từ.

**Executor saturation test:** queue đầy; xác nhận task bị reject có xử lý rõ, delivery bền vững vẫn còn để worker lấy lại và không có task bị mất âm thầm.

**Multi-instance test:** nhiều replica cùng xử lý; xác nhận limiter và backpressure dùng chung, không tạo throughput vượt policy Slack.

**Failure test:** Redis, database hoặc broker chậm/ngắt; xác nhận hệ thống chuyển sang degraded mode đã định nghĩa thay vì nhận không giới hạn hoặc mất event.

| Kịch bản | Kết quả mong đợi |
|---|---|
| `λ` thấp hơn `μ` | Queue ổn định hoặc giảm |
| Burst ngắn với `λ > μ` | Queue tăng trong capacity và drain sau burst |
| Quá tải kéo dài | Admission control/pause/coalesce được kích hoạt |
| Queue chạm high watermark | Producer/consumer được điều tiết |
| Queue giảm dưới low watermark | Resume có kiểm soát, không tạo burst |
| Event critical đến khi normal backlog lớn | Critical được ưu tiên theo policy |
| Event normal hết TTL | Suppress và lưu lý do |
| Một channel phát event dồn dập | Channel khác vẫn được phục vụ công bằng |
| Nhiều replica cùng gửi | Rate limiter dùng chung bảo vệ quota |
| Slack trả 429 | Tôn trọng `Retry-After`, không giữ worker ngủ |

## 20. Ví dụ tổng hợp: hệ thống nhận cảnh báo nhanh hơn khả năng gửi

Giả sử một hệ thống giám sát phát sinh 90 event/giây trong đợt sự cố, trong khi sender Slack chỉ có thể hoàn tất 45 delivery/giây theo rate policy và thời gian phản hồi hiện tại. Producer ghi event vào outbox. Queue depth tăng; oldest age bắt đầu tiến gần SLO. Admission controller nhận thấy backlog vượt high watermark và phân loại event.

Những incident critical được giữ riêng trong priority queue. Các cảnh báo “CPU cao” lặp theo service/environment được coalesce thành một bản ghi giữ thời điểm đầu, thời điểm cuối, số lần lặp và giá trị lớn nhất. Event informational được chuyển vào digest 5 phút. Consumer giảm tốc để không kéo thêm message vào executor; worker tiếp tục gửi theo rate limiter.

Khi Slack trả HTTP 429, adapter đọc `Retry-After`, cập nhật cooldown dùng chung và scheduler trì hoãn các delivery thuộc phạm vi bị giới hạn. Producer tiếp tục ghi các event quan trọng vào outbox trong giới hạn storage; nếu storage tiến gần ngưỡng critical, API intake trả `503` kèm `Retry-After` cho caller có khả năng retry. Chỉ event đã commit vào outbox mới được trả `202 Accepted`.

Khi tải giảm còn 15 event/giây, sender xử lý 45 delivery/giây và backlog bắt đầu drain với tốc độ ròng 30 delivery/giây. Scheduler ưu tiên incident còn mở, phát digest cho thông tin đã gộp, suppress event đã hết hạn và tăng consumer intake từ từ. Monitoring xác nhận queue age giảm, 429 trở về mức bình thường và không có backlog tăng trở lại.

Backpressure giúp hệ thống không biến một đợt event tăng đột biến thành queue vô hạn hoặc một loạt request vượt giới hạn Slack. Khi queue hữu hạn, producer có tín hiệu điều tiết, worker gửi theo capacity, event lặp được gộp và thông báo hết hạn được suppress, ứng dụng Java/Spring có thể duy trì khả năng giao nhận ổn định ngay cả khi tải đầu vào thay đổi mạnh.
