# Ranh giới giữa hàng đợi bền vững của ứng dụng với hàng đợi SDK

Một hệ thống thông báo Slack đáng tin cậy cần biết thông báo nào đang chờ gửi, thông báo nào đã gửi, thông báo nào cần thử lại và thông báo nào phải chuyển sang xử lý thủ công. Trạng thái đó thuộc về ứng dụng. Hàng đợi nội bộ, bộ lập lịch bất đồng bộ hoặc cơ chế rate limit của Java Slack SDK có thể hỗ trợ gửi request, nhưng không nên được xem là nơi lưu trữ bền vững của thông báo nghiệp vụ.

Ranh giới quan trọng là: **hàng đợi bền vững của ứng dụng quản lý vòng đời và cam kết giao thông báo; SDK thực hiện lời gọi Slack và các cơ chế truyền tải mà phiên bản SDK hỗ trợ**. Nếu ứng dụng chỉ đưa message vào một executor hoặc queue trong bộ nhớ rồi coi là đã gửi, một lần restart hoặc lỗi tiến trình có thể làm mất thông báo.

## 1. Hai loại hàng đợi giải quyết hai bài toán khác nhau

Hàng đợi bền vững của ứng dụng giữ công việc qua lần restart, triển khai lại hoặc lỗi máy chủ. Nó lưu dữ liệu đủ để worker có thể tiếp tục xử lý, theo dõi số lần thử, lịch thử lại và kết quả cuối cùng. Hàng đợi có thể được triển khai bằng database outbox, broker như RabbitMQ/Kafka hoặc dịch vụ queue có lưu trữ bền vững.

Hàng đợi hoặc buffer ở tầng SDK/client phục vụ việc thực hiện request. Tùy thư viện và cấu hình, tầng này có thể bao gồm executor bất đồng bộ, connection pool, bộ điều tiết tốc độ hoặc cơ chế chờ/thử lại khi gặp rate limit. Những cơ chế đó thường gắn với instance hoặc tiến trình đang chạy. Không được mặc định chúng lưu thông báo nghiệp vụ qua restart, cung cấp trạng thái giao hàng có thể truy vấn sau này hoặc phối hợp giới hạn tốc độ giữa nhiều instance.

| Tiêu chí | Queue bền vững của ứng dụng | Queue/buffer nội bộ SDK hoặc HTTP client |
|---|---|---|
| Mục tiêu | Quản lý công việc thông báo và vòng đời giao hàng | Điều phối request và truyền tải tới Slack |
| Nơi lưu | Database hoặc broker có persistence | Thường là bộ nhớ, executor hoặc cấu trúc nội bộ; phụ thuộc thư viện |
| Sống qua restart | Có, theo chính sách lưu trữ của hệ thống | Không được giả định; phải kiểm tra hợp đồng của SDK cụ thể |
| Retry nghiệp vụ | Có lịch, số lần thử, phân loại lỗi và dead-letter | Có thể có retry kỹ thuật trong phạm vi một lời gọi |
| Theo dõi trạng thái | Theo event ID, recipient, destination và trạng thái gửi | Thường chỉ phản ánh trạng thái của request hiện tại |
| Phạm vi rate limit | Có thể phối hợp giữa nhiều worker/instance/workspace | Thường giới hạn ở client hoặc instance được cấu hình |
| Quyết định bỏ/gửi lại | Do chính sách nghiệp vụ của ứng dụng | Do cơ chế kỹ thuật của client nếu được bật |
| Đối soát và audit | Lưu được lịch sử cần thiết | Không thay thế lịch sử nghiệp vụ |

Tên gọi “hàng đợi SDK” có thể chỉ một executor do SDK cung cấp, một bộ rate limiter, hoặc một queue do ứng dụng bọc quanh SDK. Hãy xác định đúng thành phần đang được dùng. Java Slack SDK có các client đồng bộ/bất đồng bộ và hỗ trợ xử lý request theo cấu hình; chi tiết retry, executor và rate-limit handler phụ thuộc phiên bản cùng cách khởi tạo client. Không suy ra một bảo đảm durability chỉ từ việc API có chữ async hoặc queue.

## 2. Kiến trúc nên có một nguồn sự thật cho trạng thái thông báo

Ứng dụng nên sở hữu một bản ghi bền vững cho mỗi yêu cầu gửi. Worker đọc bản ghi, dựng payload, gọi Slack adapter và cập nhật kết quả. SDK nằm sau adapter như một chi tiết triển khai truyền tải.

~~~mermaid
flowchart TB
    E["Business event"] --> O["Transactional outbox / durable queue"]
    O --> W["Notification worker"]
    W --> V["Validate + route + render"]
    V --> A["Slack adapter"]
    A --> S["Java Slack SDK / HTTP client"]
    S --> API["Slack Web API"]
    API --> R["Response"]
    R --> U["Update durable status"]
    U --> O
    W -. "lỗi tạm thời" .-> D["Retry schedule"]
    D --> O
    W -. "lỗi không thể tự sửa" .-> DLQ["Dead-letter / manual review"]
~~~

Hàng đợi bền vững trả lời các câu hỏi:

- Sự kiện nào cần gửi và gửi cho ai?
- Message thuộc workspace, destination và template nào?
- Công việc đang chờ, đang được worker xử lý, đã gửi hay đã thất bại?
- Khi nào được thử lại và đã thử bao nhiêu lần?
- Nếu không thể tự phục hồi, ai cần xem và redrive công việc?

SDK trả lời các câu hỏi ở tầng request:

- Request có được gửi tới endpoint Slack không?
- Slack trả về response nào?
- Có rate limit hoặc lỗi truyền tải không?
- Lời gọi đồng bộ/bất đồng bộ đã hoàn tất chưa?

Không để trạng thái queue nội bộ của SDK trở thành nguồn sự thật cho báo cáo vận hành. Khi ứng dụng cần biết một cảnh báo đã được Slack chấp nhận hay chưa, hãy đọc trạng thái bền vững do worker cập nhật sau khi nhận response.

## 3. Ghi outbox cùng transaction nghiệp vụ

Nếu sự kiện phát sinh từ một transaction database, mẫu transactional outbox giúp tránh tình trạng cập nhật nghiệp vụ thành công nhưng ứng dụng quên tạo yêu cầu thông báo.

Ví dụ, khi giao dịch thanh toán chuyển sang thất bại, cùng transaction ghi trạng thái thanh toán và bản ghi outbox:

~~~java
@Service
public class PaymentService {
    private final PaymentRepository payments;
    private final NotificationOutboxRepository outbox;

    @Transactional
    public void markPaymentFailed(
            String paymentId,
            String reasonCode) {

        Payment payment = payments.findById(paymentId)
            .orElseThrow();
        payment.markFailed(reasonCode);

        outbox.save(NotificationOutbox.pending(
            "payment-failed:" + paymentId,
            "payment-failed",
            "payment-alerts",
            Map.of(
                "paymentId", paymentId,
                "reasonCode", reasonCode
            )
        ));
    }
}
~~~

Ví dụ minh họa giả định repository cùng tham gia một transaction database. Event ID phải ổn định để ngăn tạo nhiều yêu cầu cho cùng một sự kiện khi business handler được gọi lặp. Không đưa bot token, webhook URL hoặc dữ liệu thẻ vào payload outbox. Worker có thể truy xuất phần dữ liệu nghiệp vụ được phép hiển thị bằng khóa tham chiếu hoặc dùng một snapshot đã được làm sạch.

Nếu dùng broker, ứng dụng có thể publish bản ghi outbox sang broker bằng một dispatcher. Việc ghi business state và publish trực tiếp tới broker không tự động nguyên tử; outbox giúp khôi phục khi một trong hai thao tác gặp lỗi. Nếu broker hỗ trợ transaction hoặc publisher confirmation, vẫn cần thiết kế cách đối soát và xử lý publish lặp.

## 4. Thiết kế bản ghi queue bền vững

Một bản ghi tối thiểu nên đủ để worker tiếp tục sau khi tiến trình bị dừng:

| Trường | Mục đích |
|---|---|
| **id** | ID nội bộ của công việc |
| **event_id** | ID ổn định để chống tạo yêu cầu trùng |
| **workspace_id** | Workspace Slack đích |
| **destination_key** | Khóa định tuyến đã allowlist |
| **template_key** | Mẫu nội dung cần render |
| **payload** | Snapshot dữ liệu đã chọn lọc hoặc khóa tham chiếu |
| **status** | pending, processing, retry_wait, sent hoặc dead |
| **attempts** | Số lần worker đã thử |
| **available_at** | Thời điểm công việc đủ điều kiện chạy |
| **lease_until** | Hạn giữ quyền xử lý của worker hiện tại |
| **last_error_code** | Mã lỗi đã làm sạch để chẩn đoán |
| **created_at / updated_at** | Thời điểm tạo và cập nhật |

Tùy hệ thống, có thể lưu thêm recipient ID, thread root timestamp, Slack message timestamp, template version, request correlation ID và thời điểm gửi. Không lưu access token hoặc webhook URL trong queue record. Worker phải lấy credential từ secret manager theo workspace installation đã xác minh.

Chọn kiểu lưu payload có chủ đích:

- **Snapshot:** lưu các trường đã chuẩn hóa tại thời điểm sự kiện. Phù hợp khi message phải phản ánh đúng trạng thái lúc phát sinh.
- **Reference:** lưu ID bản ghi nghiệp vụ rồi đọc dữ liệu mới nhất khi gửi. Phù hợp khi message phải phản ánh trạng thái hiện tại.
- **Kết hợp:** lưu snapshot các trường quan trọng và khóa tham chiếu tới hồ sơ đầy đủ.

Đừng mặc định rằng dữ liệu đọc lại sau vài phút sẽ giống dữ liệu tại thời điểm phát sinh sự kiện. Ví dụ, một ticket có thể đã được chuyển người phụ trách trước khi worker gửi. Quyết định snapshot hay reference là quyết định nghiệp vụ.

## 5. Worker claim công việc và chỉ xác nhận sau khi Slack phản hồi

Worker không nên giữ transaction database mở trong suốt một HTTP call lâu tới Slack. Thay vào đó, claim một batch bằng lease ngắn, commit trạng thái processing, gửi bên ngoài transaction, rồi cập nhật trạng thái cuối.

~~~java
@Component
public class SlackNotificationWorker {
    private final NotificationQueue queue;
    private final SlackNotificationSender sender;

    @Scheduled(fixedDelay = 1000L)
    public void poll() {
        List<QueuedNotification> jobs =
            queue.claimBatch("slack-worker", 20);

        for (QueuedNotification job : jobs) {
            deliver(job);
        }
    }

    private void deliver(QueuedNotification job) {
        try {
            SlackSendResult result = sender.send(job);
            queue.markSent(job.id(), result.channelId(), result.messageTs());
        } catch (SlackRateLimitedException ex) {
            queue.scheduleRetry(job.id(), ex.retryAt(), "ratelimited");
        } catch (SlackPermanentException ex) {
            queue.markDead(job.id(), ex.safeErrorCode());
        } catch (Exception ex) {
            queue.scheduleRetry(
                job.id(),
                queue.nextBackoff(job.attempts()),
                "temporary_delivery_error"
            );
        }
    }
}
~~~

Đây là khung minh họa; các exception và repository là thành phần nội bộ của ứng dụng. Phần claim cần cập nhật lease một cách nguyên tử để hai worker không cùng xử lý một bản ghi. Với database hỗ trợ, có thể dùng **SELECT ... FOR UPDATE SKIP LOCKED**; với broker, dùng acknowledgement/visibility timeout theo hợp đồng của broker.

Chỉ đánh dấu **sent** sau khi nhận response Slack xác nhận thành công, ví dụ response Web API có **ok: true**. Việc gọi một hàm async và nhận về Future hoặc việc đưa task vào executor chỉ chứng minh công việc đã được nhận vào tầng bất đồng bộ, chưa chứng minh Slack đã nhận message.

Nếu worker chết khi đang processing, lease hết hạn cho phép worker khác claim lại. Lease cần dài hơn thời gian xử lý thông thường hoặc được gia hạn khi upload/gửi kéo dài. Nếu lease quá ngắn, hai worker có thể gửi cùng một thông báo đồng thời.

## 6. Async client không thay thế durable queue

Client bất đồng bộ giúp thread nghiệp vụ không phải chờ trực tiếp trên lời gọi HTTP. Tuy nhiên, lời gọi async thường vẫn phụ thuộc vào bộ nhớ, executor và vòng đời tiến trình.

Ví dụ khái niệm:

~~~java
CompletableFuture<ChatPostMessageResponse> future =
    asyncMethods.chatPostMessage(request);

future.whenComplete((response, error) -> {
    if (error != null) {
        // Ghi nhận kết quả lỗi vào durable queue.
        return;
    }
    if (response.isOk()) {
        // Chỉ lúc này mới đánh dấu công việc đã gửi.
    } else {
        // Phân loại response error rồi cập nhật queue.
    }
});
~~~

Tên kiểu client và chữ ký phương thức bất đồng bộ cần đối chiếu với phiên bản Slack SDK đang dùng. Điểm cốt lõi không phụ thuộc API cụ thể: chỉ hoàn tất bản ghi durable sau khi Future đã hoàn thành và response được phân loại. Không đánh dấu sent ngay sau khi lấy được Future.

Nếu ứng dụng bị dừng trước callback, Future có thể không còn được xử lý. Bản ghi queue vẫn phải ở trạng thái processing với lease để được khôi phục. Khi callback hoàn tất, cập nhật bản ghi bằng điều kiện trạng thái/version để tránh ghi đè kết quả của worker khác sau khi lease đã hết hạn.

Executor do ứng dụng tạo quanh SDK cũng không tự trở thành queue bền vững. Một ThreadPoolTaskExecutor có queue trong bộ nhớ có thể giúp giới hạn số task đồng thời, nhưng task chờ trong queue sẽ mất khi tiến trình dừng. Dùng nó như lớp điều phối ngắn hạn sau khi đã claim công việc từ durable queue.

## 7. Ranh giới retry giữa ứng dụng và SDK

Retry có thể tồn tại ở hai tầng:

- **Retry của SDK/client:** xử lý một số lỗi truyền tải hoặc rate limit trong một lời gọi, nếu phiên bản và cấu hình hỗ trợ.
- **Retry của ứng dụng:** đưa notification job trở lại trạng thái chờ với thời điểm chạy mới, số lần thử và lịch sử lỗi.

Hai tầng phải có hợp đồng rõ ràng. Nếu SDK đã tự chờ **Retry-After** và retry bên trong một lời gọi, worker không nên đồng thời tạo một job retry khác cho cùng request trước khi lời gọi đó kết thúc. Ngược lại, nếu SDK trả lỗi rate limit cho ứng dụng, worker cần lên lịch thử lại dựa trên thời gian Slack yêu cầu.

| Tình huống | Tầng SDK/client | Tầng ứng dụng |
|---|---|---|
| HTTP 429 | Có thể chờ/retry nếu đã cấu hình | Nếu lỗi được trả về, lưu retry time theo Retry-After |
| HTTP 5xx hoặc lỗi mạng | Có thể retry có giới hạn tùy client | Quyết định job có được thử lại và giới hạn tổng số lần |
| Thiếu scope hoặc token bị thu hồi | Không thể tự sửa quyền | Đánh dấu lỗi cấu hình, dừng retry tự động và cảnh báo quản trị |
| Channel không tồn tại/không truy cập được | Không thể tự sửa định tuyến | Đưa vào trạng thái cần sửa destination hoặc dead-letter |
| Payload không hợp lệ | Không retry cùng payload | Ghi lỗi và yêu cầu sửa template/dữ liệu |
| Timeout sau khi gửi | Client không thể luôn biết Slack đã tạo message chưa | Ghi trạng thái chưa xác định và đối soát trước khi gửi lại |

Đọc tài liệu và cấu hình của đúng phiên bản Java Slack SDK đang pin để biết chính xác handler nào tự retry, điều kiện nào được retry và thời gian chờ tối đa. Tránh xếp nhiều lớp retry không giới hạn: một lần gọi SDK có thể đã thử nhiều lần, trong khi worker lại thử cả job nhiều lần, khiến tổng số request tăng rất lớn.

## 8. Phân loại lỗi và chính sách retry bền vững

Hàng đợi ứng dụng nên lưu lịch thử lại và nguyên nhân. Một chính sách cơ bản:

| Loại lỗi | Xử lý |
|---|---|
| HTTP 429 / ratelimited | Đặt available_at theo Retry-After, có thể thêm jitter sau thời điểm tối thiểu |
| HTTP 5xx | Exponential backoff có jitter, giới hạn số lần |
| Timeout/kết nối bị ngắt | Retry có giới hạn; nếu kết quả có thể đã được Slack nhận, đánh dấu trạng thái chưa xác định để đối soát |
| invalid_auth, token_revoked | Dừng gửi cho installation đó và yêu cầu cấp lại credential |
| missing_scope | Đưa vào trạng thái cần sửa quyền; không retry lặp |
| channel_not_found, not_in_channel | Sửa destination hoặc membership rồi mới redrive |
| invalid_blocks, msg_too_long | Sửa payload/template; không retry nguyên nội dung |

Backoff có thể tăng theo số lần thử, ví dụ 5 giây, 15 giây, 45 giây, 2 phút, rồi giới hạn ở một khoảng tối đa. Đây chỉ là ví dụ; điều chỉnh theo SLO và mức độ khẩn cấp. Với 429, không chọn thời điểm retry sớm hơn Retry-After.

Khi hết số lần thử, chuyển job sang **dead** hoặc dead-letter queue, giữ mã lỗi và thông tin chẩn đoán đã làm sạch. Cần có quy trình xem xét, sửa nguyên nhân và redrive có kiểm soát. Không xóa job lỗi ngay lập tức vì sẽ mất khả năng kiểm toán và điều tra.

## 9. Delivery semantics: at-least-once và nguy cơ trùng

Giữa database/broker và Slack không có một transaction phân tán nguyên tử bao trùm cả việc gửi message lẫn xác nhận queue. Vì vậy, một tình huống có thể xảy ra:

1. Worker gọi Slack.
2. Slack tạo message thành công.
3. Kết nối bị ngắt trước khi worker nhận response hoặc trước khi worker ghi trạng thái sent.
4. Lease hết hạn và job được gửi lại.
5. Người nhận thấy hai message cho cùng một sự kiện.

Đây là lý do hệ thống thường hướng tới **at-least-once delivery**: không âm thầm bỏ mất công việc, chấp nhận rằng một số trường hợp chưa xác định có thể cần đối soát để hạn chế trùng. Không tuyên bố exactly-once chỉ vì queue có acknowledgement.

Giảm trùng bằng cách:

- Tạo event ID ổn định và unique constraint khi enqueue.
- Lưu trạng thái từng lần gửi và timestamp Slack khi có.
- Đính kèm mã sự kiện dễ nhận biết trong message.
- Với endpoint hỗ trợ khóa chống trùng hoặc client message ID, dùng theo đúng tài liệu phương thức và giới hạn của nó; không giả định mọi endpoint hỗ trợ.
- Đối soát các request timeout trước khi redrive nếu có thể tra cứu message.

Idempotency ở bước enqueue ngăn cùng business event tạo nhiều job. Nó không tự bảo đảm Slack chỉ hiển thị một message khi worker không nhận được response. Đây là hai vấn đề khác nhau.

## 10. Rate limit khi có nhiều worker hoặc nhiều instance

Rate limit của Slack áp dụng theo phương thức và các điều kiện workspace/token tương ứng. Một limiter nằm trong một SDK client chỉ có thể điều phối những request mà client đó nhìn thấy. Nếu ứng dụng chạy nhiều pod, mỗi pod có client và limiter riêng, tổng lưu lượng vẫn có thể vượt giới hạn chung.

Queue bền vững cho phép ứng dụng điều phối tốc độ trước khi gọi SDK:

- Giới hạn số job được claim mỗi chu kỳ.
- Giới hạn đồng thời theo workspace hoặc installation.
- Áp dụng quota riêng cho từng nhóm phương thức API khi cần.
- Ưu tiên cảnh báo nghiêm trọng hơn báo cáo định kỳ.
- Giãn tải khi Slack trả 429 bằng cách cập nhật thời điểm khả dụng của job.
- Giới hạn số request đang bay để không làm cạn executor/connection pool.

Nếu cần phối hợp giữa nhiều instance, dùng distributed rate limiter, lease theo workspace hoặc phân vùng queue theo installation. Không dựa vào biến static hoặc semaphore trong một JVM để kiểm soát toàn cụm.

Ví dụ phân nhóm:

| Nhóm job | Chính sách |
|---|---|
| P1: cảnh báo sự cố nghiêm trọng | Ưu tiên cao, nhưng vẫn tôn trọng rate limit Slack |
| P2: cập nhật ticket | Tốc độ bình thường, có thể gộp cập nhật lặp |
| P3: báo cáo định kỳ | Có thể trì hoãn hoặc gộp khi queue tăng |

Không dùng nhiều worker hơn để giải quyết queue backlog nếu nguyên nhân là Slack rate limit. Tăng concurrency trong tình huống đó có thể làm nhiều request bị 429 hơn và kéo dài backlog.

## 11. Backpressure và giới hạn bộ nhớ

Durable queue có thể tích lũy công việc trong database/broker, còn executor và HTTP client cần giới hạn số task đang chạy trong bộ nhớ. Không đọc toàn bộ queue vào một danh sách lớn hoặc nạp mọi payload vào heap.

Các biện pháp:

- Claim batch nhỏ, ví dụ 10–50 job tùy kích thước payload và năng lực worker.
- Giới hạn queue capacity của executor.
- Khi executor đầy, ngừng claim job mới thay vì tiếp tục tạo task.
- Dùng streaming cho file lớn; không giữ nhiều bản sao byte array trong heap.
- Giám sát tuổi của job cũ nhất, độ dài backlog và thời gian chờ.
- Đặt giới hạn theo workspace để một installation bị rate limit không chặn mọi tenant.

Backpressure phải tác động tới nơi nhận công việc. Nếu executor không còn capacity, worker nên để job ở durable queue chờ lần claim sau. Không lấy job ra, đưa vào một queue bộ nhớ không giới hạn rồi mới phát hiện hệ thống quá tải.

## 12. Thứ tự gửi và cập nhật cùng thread

Một sự kiện có thể tạo message gốc rồi nhiều reply. Nếu nhiều worker xử lý song song, reply có thể đến trước message gốc hoặc đảo thứ tự. Hãy lưu quan hệ giữa event ID, channel ID và root timestamp, rồi phân vùng hoặc khóa theo khóa định tuyến phù hợp.

Ví dụ:

- Message gốc của sự cố được gửi và Slack trả timestamp.
- Worker lưu root timestamp cùng event ID.
- Các cập nhật sau được xếp theo sequence number và dùng cùng thread timestamp.
- Chỉ cho phép cập nhật số N chạy sau khi cập nhật số N-1 đã hoàn tất hoặc được xử lý theo chính sách lỗi.

Không dùng timestamp do ứng dụng tự tạo thay cho timestamp Slack trả về. Nếu gửi root bị timeout và chưa biết Slack đã tạo message hay chưa, không tự tạo root thứ hai trước khi đối soát.

Nếu không cần thứ tự tuyệt đối, có thể gửi độc lập nhưng message phải chứa thời điểm sự kiện và sequence/correlation ID để người nhận tự hiểu tiến trình.

## 13. Graceful shutdown và phục hồi sau restart

Khi Spring Boot nhận tín hiệu dừng:

1. Ngừng claim job mới.
2. Cho các lời gọi đang chạy hoàn tất trong khoảng thời gian shutdown được cấu hình.
3. Lưu kết quả thành công/thất bại nếu nhận được response.
4. Để job chưa hoàn tất ở trạng thái processing có lease; sau khi lease hết hạn, worker khác có thể claim lại.
5. Không xóa queue hoặc đánh dấu sent chỉ vì task đã được đưa vào executor.

Thời gian shutdown phải phối hợp với timeout HTTP và lease. Nếu ứng dụng dừng nhanh hơn timeout của request, worker có thể không ghi được kết quả. Nếu lease hết hạn trong khi request cũ vẫn đang chạy, một worker khác có thể gửi trùng. Dùng lease đủ dài, heartbeat/gia hạn khi cần và kiểm tra owner/version khi cập nhật trạng thái.

Sau restart, worker chỉ đọc các job pending, retry_wait đã đến hạn và processing có lease hết hạn. Không phụ thuộc vào một danh sách task còn trong bộ nhớ trước khi tiến trình dừng.

## 14. Ví dụ ranh giới giữa queue và Slack adapter trong Spring

Định nghĩa interface gửi để tầng queue không phụ thuộc vào chi tiết SDK:

~~~java
public interface SlackTransport {
    SlackSendResult send(SlackOutboundMessage message)
        throws SlackTransportException;
}

public record SlackOutboundMessage(
    String workspaceId,
    String destinationKey,
    String text,
    String threadTs,
    String eventId
) {}

public record SlackSendResult(
    String channelId,
    String messageTs
) {}
~~~

Adapter dùng Java Slack SDK:

~~~java
public class SlackSdkTransport implements SlackTransport {
    private final SlackMethodsClientProvider clients;
    private final SlackDestinationResolver destinations;

    @Override
    public SlackSendResult send(SlackOutboundMessage message) {
        String channelId = destinations.resolve(
            message.workspaceId(),
            message.destinationKey()
        );
        MethodsClient methods = clients.forWorkspace(message.workspaceId());

        ChatPostMessageRequest.Builder request =
            ChatPostMessageRequest.builder()
                .channel(channelId)
                .text(message.text())
                .unfurlLinks(false)
                .unfurlMedia(false);

        if (message.threadTs() != null) {
            request.threadTs(message.threadTs());
        }

        ChatPostMessageResponse response =
            methods.chatPostMessage(request.build());

        if (!response.isOk()) {
            throw SlackTransportException.from(response.getError());
        }
        return new SlackSendResult(channelId, response.getTs());
    }
}
~~~

Các provider, resolver và exception trong ví dụ là thành phần nội bộ. Đoạn code tập trung vào ranh giới: adapter chỉ gửi một message đã được chuẩn bị; nó không tự quản lý backlog, retry schedule hoặc dead-letter. Worker gọi adapter và cập nhật durable queue theo kết quả.

Không đặt logic claim/ack vào Slack adapter. Nếu adapter tự enqueue một task vào executor rồi trả về “thành công”, hãy đặt tên kết quả là accepted-for-execution hoặc queued-in-memory, không gọi đó là sent.

## 15. Theo dõi queue và SDK riêng biệt

Hai tầng cần metric riêng để xác định backlog nằm ở đâu:

| Nhóm metric | Ví dụ | Câu hỏi trả lời |
|---|---|---|
| Durable queue | pending count, oldest job age, retry count, dead count | Ứng dụng còn bao nhiêu thông báo chưa xử lý? |
| Worker | claimed jobs, processing duration, lease expiry, worker concurrency | Worker có đọc và xử lý công việc đều không? |
| SDK/HTTP | request latency, timeout, 429, 5xx, in-flight requests | Lời gọi Slack có chậm hoặc bị giới hạn không? |
| Delivery | success rate, failure category, duplicate suspicion | Slack đã chấp nhận bao nhiêu thông báo? |

Không gắn token, webhook URL, nội dung message hoặc email người nhận vào metric label. Dùng workspace/destination key đã được làm sạch và mã lỗi có cardinality giới hạn.

Một số tình huống chẩn đoán:

- **Queue tăng, SDK latency bình thường:** worker thiếu capacity, không claim được job hoặc có lỗi mapper.
- **Queue tăng cùng 429:** tốc độ gửi vượt giới hạn; cần điều tiết theo workspace/method.
- **Queue thấp nhưng SDK in-flight tăng:** executor hoặc client đang giữ quá nhiều request.
- **Dead-letter tăng do missing_scope:** cần sửa installation/scopes, không tăng worker.
- **Oldest job age tăng sau deploy:** kiểm tra worker lifecycle, lease và graceful shutdown.

## 16. Kiểm thử ranh giới và tình huống lỗi

Kiểm thử tầng durable queue bằng database/broker test thật hoặc test container phù hợp; kiểm thử Slack adapter bằng mock client hoặc HTTP stub. Không cần gọi Slack production để chứng minh transaction, lease hoặc retry schedule.

Các trường hợp nên có:

1. Business transaction rollback thì outbox record cũng rollback.
2. Business transaction commit thì outbox record tồn tại sau restart.
3. Hai worker claim đồng thời không nhận cùng lease hợp lệ.
4. Worker chết khi processing; job được claim lại sau khi lease hết hạn.
5. Adapter trả ok: true; worker mới đánh dấu sent.
6. SDK async trả Future; queue không đánh dấu sent trước khi Future hoàn tất thành công.
7. HTTP 429 được lên lịch theo Retry-After.
8. missing_scope và invalid_auth không bị retry liên tục.
9. Timeout sau khi gửi tạo trạng thái chưa xác định để đối soát.
10. Enqueue cùng event ID không tạo hai job nếu unique constraint được thiết kế.
11. Executor đầy thì worker ngừng claim thêm job.
12. Shutdown không làm mất công việc chưa hoàn tất.
13. Nhiều instance chia sẻ rate limit theo workspace.
14. Một workspace bị 429 không làm nghẽn mọi workspace khác.
15. Dead-letter có thể được xem xét và redrive sau khi sửa nguyên nhân.

Test tích hợp Slack thật chỉ nên dùng workspace sandbox, channel thử nghiệm và message giả lập. Kiểm tra cả response ok lẫn timestamp Slack trả về.

## 17. Checklist chọn đúng ranh giới

- [ ] Mỗi yêu cầu thông báo có bản ghi bền vững trước khi worker gửi.
- [ ] Business state và outbox được ghi trong cùng transaction khi phù hợp.
- [ ] Queue lưu event ID, destination/template key và trạng thái, không lưu secret.
- [ ] Worker claim bằng lease hoặc acknowledgement có cơ chế phục hồi.
- [ ] Chỉ đánh dấu sent sau response Slack xác nhận thành công.
- [ ] Async Future hoặc executor acceptance không bị xem là delivery success.
- [ ] Retry SDK và retry ứng dụng có giới hạn, không nhân số lần thử ngoài dự kiến.
- [ ] HTTP 429 tôn trọng Retry-After.
- [ ] Lỗi cấu hình được đưa sang trạng thái cần sửa hoặc dead-letter.
- [ ] Có cách xử lý timeout chưa xác định và nguy cơ message trùng.
- [ ] Rate limit phối hợp theo workspace khi chạy nhiều instance.
- [ ] Backpressure giới hạn batch, concurrency và bộ nhớ.
- [ ] Shutdown và restart không làm mất công việc đang chờ.
- [ ] Metric queue, worker, SDK và delivery được theo dõi riêng.

Hàng đợi bền vững của ứng dụng chịu trách nhiệm giữ lời hứa nghiệp vụ và theo dõi kết quả giao thông báo. SDK chịu trách nhiệm giúp ứng dụng gọi Slack theo API và cơ chế truyền tải của thư viện. Giữ ranh giới này rõ ràng để restart, rate limit, lỗi mạng hoặc tăng số worker không làm mất dấu những thông báo còn phải gửi.
