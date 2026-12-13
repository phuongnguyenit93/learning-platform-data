# Giới hạn phối hợp của bộ nhớ trong JVM khi chạy nhiều instance

Bộ nhớ trong JVM rất hữu ích để phối hợp các luồng trong cùng một tiến trình Java, nhưng không phải cơ chế đồng bộ dùng chung cho nhiều instance của ứng dụng. Khi dịch vụ thông báo Slack chạy trên nhiều pod, container hoặc máy chủ, mỗi instance có heap, static field, lock, cache và scheduler riêng. Một instance không nhìn thấy trạng thái đang giữ trong bộ nhớ của instance khác. Vì vậy, dùng synchronized, ReentrantLock, ConcurrentHashMap hoặc AtomicInteger để giới hạn gửi Slack chỉ bảo vệ được phạm vi process đang chạy.

Trong module SUPPORT_NOTIFICATION_SLACK, giới hạn này ảnh hưởng trực tiếp tới việc tránh gửi trùng, điều phối refresh token, quản lý lịch gửi và tuân thủ rate limit của Slack. Bài này phân biệt đồng bộ trong một JVM với phối hợp giữa nhiều instance, chỉ ra các lỗi thường gặp khi scale hoặc restart, rồi trình bày cách chuyển trạng thái cần chia sẻ sang database, Redis hoặc message queue.

## 1. Bộ nhớ trong JVM có phạm vi ở đâu?

Mỗi JVM có heap và vùng nhớ riêng. Những object được tạo trong heap chỉ được các thread trong cùng JVM truy cập thông qua các tham chiếu hợp lệ. Một static field cũng chỉ là static trong phạm vi class được nạp bởi một classloader của tiến trình đó; nó không trở thành biến dùng chung giữa các tiến trình Java khác.

Ví dụ, nếu hai instance cùng chạy class dưới đây:

~~~java
public final class SlackSendGuard {
    private static final AtomicInteger IN_FLIGHT = new AtomicInteger();

    private SlackSendGuard() {
    }

    public static boolean tryEnter(int limit) {
        while (true) {
            int current = IN_FLIGHT.get();
            if (current >= limit) {
                return false;
            }
            if (IN_FLIGHT.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }

    public static void leave() {
        IN_FLIGHT.decrementAndGet();
    }
}
~~~

Mỗi JVM có một biến IN_FLIGHT riêng. Nếu giới hạn là 10 và ứng dụng có ba instance, mỗi instance có thể cho phép tối đa 10 lời gọi đồng thời. Tổng số lời gọi đang chạy có thể lên tới 30. AtomicInteger bảo đảm thao tác tăng/đọc an toàn giữa các thread của cùng JVM; nó không tạo ra một bộ đếm toàn cụm.

Caller chỉ gọi leave sau khi tryEnter trả về true và phải đặt lời gọi leave trong finally sau khi công việc kết thúc. Nếu không ghép cặp acquire/release chính xác, bộ đếm local có thể lệch và từ chối hoặc cho phép quá số lời gọi dự kiến.

Các cơ chế sau đều có phạm vi process-local nếu chỉ được tạo trong ứng dụng:

| Cơ chế | Phạm vi bảo vệ | Không bảo đảm |
|---|---|---|
| synchronized | Các thread khóa cùng monitor trong một JVM | Khóa thread ở JVM khác |
| ReentrantLock | Các thread dùng cùng instance lock trong một JVM | Đồng bộ giữa các container |
| AtomicInteger / AtomicLong | Cập nhật nguyên tử trên một biến trong heap | Bộ đếm toàn cụm |
| ConcurrentHashMap | Truy cập đồng thời an toàn vào map trong một JVM | Map dùng chung giữa các instance |
| static field | Các class instance trong cùng phạm vi classloader | Trạng thái chung của nhiều tiến trình |
| ScheduledExecutorService | Lịch chạy của tiến trình sở hữu scheduler | Một lịch duy nhất cho toàn cụm |
| BlockingQueue trong bộ nhớ | Producer/consumer trong một JVM | Hàng đợi bền vững hoặc chia sẻ qua restart |

Một ngoại lệ quan trọng là các thư viện có thể cung cấp adapter lưu trạng thái ra hệ thống bên ngoài. Khi đó, khả năng phối hợp phân tán đến từ database, Redis, queue hoặc dịch vụ điều phối mà adapter sử dụng, không phải từ bản thân object Java.

## 2. Vì sao đồng bộ trong một JVM vẫn hữu ích?

Trong một instance, nhiều request hoặc worker có thể cùng gửi thông báo. Nếu tất cả cùng cập nhật một object hoặc cùng thao tác với một tài nguyên không thread-safe, race condition có thể xảy ra. Các primitive trong Java giải quyết loại vấn đề này.

Ví dụ dùng ConcurrentHashMap và compute để cập nhật số lần gửi trong cùng JVM:

~~~java
public class LocalSendCounter {
    private final ConcurrentHashMap<String, AtomicInteger> counters =
            new ConcurrentHashMap<>();

    public int increment(String destinationKey) {
        return counters.computeIfAbsent(
                destinationKey,
                key -> new AtomicInteger()
        ).incrementAndGet();
    }

    public int current(String destinationKey) {
        AtomicInteger counter = counters.get(destinationKey);
        return counter == null ? 0 : counter.get();
    }
}
~~~

Cách này phù hợp để thống kê nhanh trong một instance, hiển thị metric cục bộ hoặc hỗ trợ logic không cần nhất quán toàn cụm. Nếu destinationKey có thể tăng không giới hạn, map cũng có thể tăng mãi; cần giới hạn tập key hoặc có chính sách dọn dẹp phù hợp.

Một ví dụ khác là giới hạn số request đồng thời tới Slack trong một instance:

~~~java
public class LocalSlackConcurrencyLimiter {
    private final Semaphore permits;

    public LocalSlackConcurrencyLimiter(int maxConcurrentCalls) {
        this.permits = new Semaphore(maxConcurrentCalls);
    }

    public boolean tryAcquire() {
        return permits.tryAcquire();
    }

    public void release() {
        permits.release();
    }
}
~~~

Caller phải release permit trong finally sau khi hoàn tất lời gọi:

~~~java
if (!limiter.tryAcquire()) {
    throw new SlackCapacityException("Local Slack capacity reached");
}

try {
    return slackSender.send(notification);
} finally {
    limiter.release();
}
~~~

Semaphore này giới hạn số lời gọi đang chạy trong một JVM. Nếu hệ thống có bốn instance, mỗi instance có thể cấp cùng số permit. Không được diễn giải giới hạn cục bộ thành giới hạn toàn workspace Slack.

Đồng bộ trong JVM vẫn cần thiết ngay cả khi ứng dụng chạy nhiều instance: mỗi instance cần bảo vệ object cục bộ của nó. Tuy nhiên, trạng thái quyết định quyền gửi chung, thứ tự xử lý toàn cụm hoặc số request Slack của cả workspace phải được quản lý ở một nơi có thể chia sẻ.

## 3. Điều gì xảy ra khi tăng số instance?

Giả sử một dịch vụ Spring Boot ban đầu chạy một instance. Một bộ đếm local giới hạn 5 message mỗi giây có thể hoạt động như mong muốn. Khi autoscaling tăng lên bốn instance, mỗi instance vẫn có bộ đếm riêng và có thể phát 5 message mỗi giây. Tổng tốc độ có thể tăng lên khoảng 20 message mỗi giây nếu tải phân bố đều.

~~~mermaid
flowchart TB
    Q[Notification events] --> LB[Load balancer / queue consumers]
    LB --> A[Instance A<br/>Local counter = 5/s]
    LB --> B[Instance B<br/>Local counter = 5/s]
    LB --> C[Instance C<br/>Local counter = 5/s]
    A --> S[Slack API]
    B --> S
    C --> S
    S --> R[Workspace rate limits]
~~~

Vấn đề không chỉ là rate limit. Mỗi instance còn có thể:

- Chạy cùng một scheduled job và gửi một bản thông báo giống nhau.
- Cùng thấy access token sắp hết hạn rồi đồng thời refresh một refresh token.
- Cùng xử lý một event được queue giao lại hoặc cùng retry sau timeout.
- Cùng nhận một incident và gửi hai message gốc thay vì một.
- Có cache khác nhau về installation, channel mapping hoặc quyền đã được cập nhật.
- Giữ một trạng thái gửi trong RAM rồi mất trạng thái đó khi container restart.

Sticky session ở load balancer không giải quyết được các vấn đề này. Request có thể được chuyển sang instance khác khi instance cũ bị thay thế, lỗi hoặc không còn sẵn sàng. Sticky session cũng không đồng bộ scheduler, worker, queue hoặc token refresh.

## 4. Restart và triển khai cũng làm mất trạng thái local

Bộ nhớ JVM không phải nơi lưu trạng thái cần tồn tại qua vòng đời tiến trình. Khi JVM dừng hoặc container được thay thế:

- Atomic counter trở về giá trị khởi tạo.
- Lock và semaphore biến mất.
- Cache local mất dữ liệu chưa được lưu nơi khác.
- Scheduled task đang chờ có thể bị bỏ.
- Message đang nằm trong in-memory queue có thể mất.
- Dấu hiệu cho biết event đã được xử lý có thể biến mất.

Ví dụ, một instance gửi message thành công tới Slack nhưng chưa kịp lưu kết quả vào database thì bị restart. Sau khi khởi động, instance khác đọc lại event còn ở trạng thái chờ và gửi thêm một message. Đây là lỗi ở ranh giới giữa hệ thống ngoài và lưu trữ nội bộ; lock trong JVM không thể tạo transaction nguyên tử giữa Slack và database.

Đối với thông báo vận hành, trạng thái cần tồn tại qua restart thường gồm event ID, workspace, destination, trạng thái gửi, số lần thử, thời điểm retry, message channel/ts nếu có và kết quả lỗi đã làm sạch. Hãy lưu chúng trong database hoặc hệ thống queue bền vững.

## 5. Phân biệt bốn bài toán phối hợp

Không phải vấn đề nào cũng cần distributed lock. Trước tiên, xác định hệ thống cần phối hợp điều gì:

| Bài toán | Câu hỏi | Cơ chế thường phù hợp |
|---|---|---|
| Thread safety | Nhiều thread trong một JVM cùng sửa object nào? | synchronized, Lock, atomic, concurrent collection |
| Tránh xử lý cùng event nhiều lần | Hai worker có thể cùng xử lý một event? | Unique constraint, idempotency key, queue acknowledgement |
| Chỉ một worker thực hiện tác vụ tại một thời điểm | Nhiều instance có thể refresh cùng installation hoặc chạy cùng job? | Database lock, lease/lock phân tán, leader election |
| Giới hạn tốc độ toàn cụm | Tổng request từ mọi instance có vượt ngưỡng không? | Distributed rate limiter, queue pacing hoặc reservation trong database |

Một distributed lock không tự giải quyết rate limit, idempotency và durability cùng lúc. Ngược lại, unique constraint không tự điều tiết tốc độ gửi. Chọn cơ chế theo thuộc tính cần bảo vệ.

## 6. Dùng database làm nguồn trạng thái chung

Database phù hợp khi ứng dụng đã có lưu trữ nghiệp vụ và cần tính nhất quán, audit hoặc truy vấn trạng thái. Ví dụ, bảng outbox có thể lưu mỗi thông báo cần gửi:

~~~sql
CREATE TABLE slack_outbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    destination_key VARCHAR(50) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    lease_owner VARCHAR(100),
    lease_until TIMESTAMP,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, event_id, destination_key)
);
~~~

Unique constraint ngăn ứng dụng tạo nhiều outbox record cho cùng một sự kiện, workspace và đích nhận theo quy tắc này. Nếu một event hợp lệ cần gửi nhiều loại message tới cùng destination, hãy bổ sung loại message vào khóa duy nhất để không loại bỏ thông báo hợp lệ.

Có thể claim một công việc bằng transaction và khóa hàng. Ví dụ SQL khái niệm với database hỗ trợ SELECT FOR UPDATE SKIP LOCKED:

~~~sql
BEGIN;

SELECT id
FROM slack_outbox
WHERE status IN ('PENDING', 'RETRY')
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
ORDER BY created_at
LIMIT 1
FOR UPDATE SKIP LOCKED;

-- Update the selected row to SENDING and set lease_owner/lease_until.

COMMIT;
~~~

Cú pháp và cách trả về ID được chọn phụ thuộc hệ quản trị cơ sở dữ liệu. SKIP LOCKED giúp nhiều worker lấy các hàng khác nhau mà không chờ nhau trên cùng một hàng. Transaction chỉ nên giữ đủ lâu để claim và cập nhật trạng thái; không giữ row lock trong khi gọi Slack qua mạng.

Sau khi claim, worker gửi message tới Slack bên ngoài transaction. Nếu Slack trả thành công, worker lưu channel/ts và chuyển trạng thái sang SENT trong transaction tiếp theo. Nếu lỗi tạm thời, tăng attempts và đặt next_attempt_at. Nếu worker chết, lease có thể hết hạn để công việc được claim lại; trường hợp kết quả gửi chưa rõ phải được xử lý riêng để tránh tạo message trùng.

## 7. Dùng database lock cho tác vụ theo installation

Một số tác vụ cần một worker điều phối cho mỗi installation, chẳng hạn refresh token rotation. Có thể dùng row lock hoặc lease trong database theo workspace/installation.

Ví dụ bảng installation có thể chứa version và thời hạn lease:

~~~sql
CREATE TABLE slack_installation (
    workspace_id VARCHAR(32) PRIMARY KEY,
    bot_access_token_encrypted TEXT,
    refresh_token_encrypted TEXT,
    access_token_expires_at TIMESTAMP,
    lock_owner VARCHAR(100),
    lock_until TIMESTAMP,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

Luồng tổng quát:

1. Worker đọc installation và nhận thấy access token sắp hết hạn.
2. Worker bắt đầu transaction và khóa hàng installation.
3. Worker kiểm tra lại expires_at và trạng thái sau khi đã có khóa.
4. Nếu vẫn cần refresh, worker ghi lease/version hoặc chuyển trạng thái REFRESHING rồi commit.
5. Worker thực hiện OAuth refresh bên ngoài transaction.
6. Worker cập nhật access token, refresh token, thời hạn và version trong một transaction mới.
7. Worker khác đọc lại bản ghi mới nhất thay vì sử dụng token cũ đã cache.

Không giữ database transaction và row lock trong suốt HTTP call nếu có thể tránh. Một request Slack chậm có thể giữ lock lâu, làm giảm throughput và gây deadlock hoặc timeout. Với lease, phải có thời hạn, định danh owner duy nhất và cơ chế kiểm tra quyền sở hữu trước khi ghi kết quả.

Khi refresh token được xoay vòng, cập nhật access token mới và refresh token mới như một đơn vị nhất quán. Dùng optimistic version hoặc điều kiện WHERE version = :expectedVersion để instance cũ không ghi đè kết quả mới hơn.

## 8. Dùng Redis hoặc dịch vụ điều phối phân tán

Redis có thể cung cấp trạng thái dùng chung với độ trễ thấp. Các ứng dụng thường dùng Redis cho distributed lock, counter, token bucket, cooldown hoặc cache installation. Cần dùng thao tác nguyên tử phía Redis; mô hình đọc giá trị, tính ở Java rồi ghi lại có thể mất cập nhật khi nhiều instance chạy đồng thời.

### Distributed lock với lease

Một lock Redis thường được tạo bằng thao tác nguyên tử có điều kiện như SET key owner NX PX ttl. owner là một giá trị ngẫu nhiên duy nhất của lần giữ lock, còn ttl là thời hạn lease. Nếu key đã tồn tại, instance khác chưa lấy được lock.

Ví dụ lệnh khái niệm:

~~~text
SET slack:refresh:workspace:T123 owner-token NX PX 30000
~~~

Khi giải phóng, không được xóa key chỉ bằng DEL một cách mù quáng. Lease cũ có thể đã hết hạn và một instance khác đã lấy lock mới. Owner cũ nếu xóa key sẽ vô tình xóa lock của owner mới. Hãy dùng Lua script hoặc primitive tương đương để chỉ xóa khi giá trị owner trong key vẫn khớp token của mình.

Lease có thể hết hạn khi worker đang dừng lâu do GC pause, network delay hoặc tác vụ kéo dài. Khi đó, worker thứ hai có thể lấy lock trong khi worker đầu vẫn tiếp tục chạy. Đối với thao tác ghi dữ liệu quan trọng, cần fencing token tăng đơn điệu hoặc version được kiểm tra ở hệ thống đích để từ chối owner cũ. Lock chỉ giảm khả năng chạy đồng thời; nó không tự chứng minh worker đang ghi vẫn là owner mới nhất.

### Distributed rate limiter

Nếu ba instance cùng gửi message tới một workspace, limiter cần đếm hoặc cấp quyền trên một trạng thái chung. Có thể dùng Redis Lua để cập nhật token bucket/sliding window một cách nguyên tử hoặc dùng thư viện distributed rate limiter đã được vận hành và kiểm thử.

Không nên dùng INCR riêng lẻ mà không có chính sách thời gian, TTL và xử lý lỗi. Fixed window có thể cho phép burst ở ranh giới hai cửa sổ. Token bucket cho phép burst có kiểm soát; sliding window có thể phân phối request đều hơn nhưng tốn trạng thái hơn. Chọn thuật toán dựa trên yêu cầu lưu lượng và giới hạn Slack áp dụng.

Rate limit nên được phân vùng theo các khóa phù hợp như workspace và phương thức API. Không giả định một giới hạn toàn cục duy nhất cho mọi API method hoặc mọi workspace. Khi Slack trả HTTP 429, header Retry-After là tín hiệu thời gian chờ cần tuân thủ; cập nhật trạng thái limiter dùng chung để mọi instance cùng tạm dừng nhóm request bị giới hạn, thay vì chỉ instance nhận được 429 dừng gửi.

## 9. Dùng message queue để điều phối việc gửi

Queue bền vững tách sự kiện nghiệp vụ khỏi lời gọi Slack. Nhiều instance có thể làm consumer, nhưng broker phân phối mỗi message theo semantics của hệ thống queue. Một số broker cho phép partition theo key để các message cùng workspace hoặc destination được xử lý tuần tự trong một partition.

Luồng tham khảo:

~~~mermaid
flowchart LR
    E[Business event] --> O[Database outbox]
    O --> P[Outbox publisher]
    P --> Q[Durable queue]
    Q --> W1[Slack worker A]
    Q --> W2[Slack worker B]
    Q --> W3[Slack worker C]
    W1 --> API[Slack Web API]
    W2 --> API
    W3 --> API
    API --> R[Persist response and status]
~~~

Queue hỗ trợ:

- Giữ công việc qua restart của worker.
- Giới hạn số consumer hoặc tốc độ đọc.
- Retry và dead-letter queue.
- Phân vùng theo workspace/destination để kiểm soát thứ tự.
- Tách việc gửi Slack khỏi request nghiệp vụ chính.

Queue không tự bảo đảm mỗi message chỉ được xử lý đúng một lần ở phía Slack. Broker có thể giao lại khi consumer chết sau khi Slack đã tạo message nhưng trước khi ACK queue. Worker cần idempotency và trạng thái gửi để đối soát. Nếu API Slack không cung cấp idempotency key cho thao tác cụ thể, không thể giả định retry sẽ tự loại bỏ message trùng.

Với thông báo thuộc cùng incident, có thể partition theo workspace + incident ID để giữ thứ tự các cập nhật. Với rate limit theo workspace + method, cần một cơ chế pacing chung cho nhóm consumer; chỉ partition theo incident không đủ nếu nhiều incident khác nhau cùng gọi một method.

## 10. Điều phối refresh token khi có nhiều instance

Token rotation là ví dụ điển hình mà local lock không đủ. Giả sử hai instance cùng đọc một installation và thấy access token sắp hết hạn. Cả hai có thể dùng cùng refresh token. Nếu một lần refresh thành công và Slack trả refresh token mới, lần còn lại có thể dùng refresh token cũ và thất bại. Tệ hơn, một worker có thể ghi đè dữ liệu mới bằng kết quả stale.

Một quy trình an toàn cần:

1. Lưu token theo installation/workspace trong kho dùng chung.
2. Lưu expires_at, version và trạng thái refresh.
3. Dùng distributed lock hoặc cơ chế claim có điều kiện để chỉ một worker refresh installation tại một thời điểm.
4. Sau khi có quyền xử lý, đọc lại version và token mới nhất.
5. Gọi Slack OAuth refresh.
6. Ghi access token mới, refresh token mới, expires_at và version trong một cập nhật có điều kiện.
7. Nếu lease hết hạn hoặc version đã thay đổi, không ghi đè dữ liệu mới hơn.
8. Worker khác đọc lại installation sau khi refresh hoàn tất.

Không lưu access token hoặc refresh token trong log. Nếu refresh token bị từ chối, phân biệt token đã bị revoke hoặc hết hiệu lực với lỗi mạng tạm thời; không lặp vô hạn cùng một refresh token.

## 11. Điều phối rate limit và retry Slack trên toàn cụm

Mỗi instance có thể có retry policy riêng, nhưng nếu tất cả cùng retry ngay sau lỗi, chúng có thể tạo một đợt request lớn hơn. Một lỗi Slack tạm thời hoặc rate limit có thể biến thành retry storm.

Nên có một hàng đợi hoặc limiter dùng chung theo workspace và API method. Khi nhận HTTP 429:

1. Đọc Retry-After từ response.
2. Tính thời điểm sớm nhất được phép gửi lại.
3. Ghi thời điểm đó vào limiter dùng chung hoặc trạng thái queue.
4. Các instance khác kiểm tra cùng trạng thái trước khi phát request mới thuộc phạm vi bị giới hạn.
5. Lên lịch retry sau thời gian chờ, thêm jitter khi phù hợp để tránh nhiều worker cùng thức dậy một lúc.

Với lỗi mạng hoặc 5xx có thể retry theo exponential backoff và jitter với số lần thử tối đa. Không retry lỗi thiếu scope, token bị revoke, channel không tồn tại hoặc payload không hợp lệ trước khi sửa nguyên nhân.

Không phải mọi lỗi đều an toàn để gửi lại. Nếu request chat.postMessage timeout, Slack có thể đã tạo message nhưng response không tới backend. Đánh dấu kết quả là UNKNOWN, lưu mã sự kiện và dùng quy trình đối soát; retry mù có thể tạo message thứ hai. Đối với lỗi rate limit có response rõ ràng cho biết request bị giới hạn, xử lý theo chính sách retry tương ứng của API client.

## 12. Tránh scheduled job chạy trùng trên nhiều instance

Một Scheduled annotation trong Spring được thực thi bởi scheduler của mỗi ứng dụng. Nếu chạy ba instance, cả ba có thể thực hiện cùng một lịch gửi báo cáo. Việc chỉ dùng synchronized trong method không ngăn instance khác chạy cùng thời điểm.

Các lựa chọn:

- Dùng một scheduler riêng biệt với số replica được kiểm soát, nếu tác vụ thực sự chỉ cần một nơi chạy.
- Dùng distributed scheduler hoặc job store có cơ chế claim/lock chung.
- Dùng lease trong database/Redis để chọn một instance thực hiện công việc.
- Đưa lịch chạy thành event duy nhất vào queue và để consumer xử lý theo partition.
- Bổ sung unique constraint/idempotency key theo kỳ báo cáo để tránh tạo cùng một thông báo hai lần.

Một khóa idempotency cho báo cáo định kỳ có thể dựa trên workspace + report type + ngày/kỳ báo cáo. Nếu job chạy lại do restart, database sẽ nhận ra bản ghi kỳ đó đã được tạo hoặc gửi. Hãy quyết định rõ job có thể gửi lại khi kết quả trước chưa xác định hay phải chuyển sang đối soát.

## 13. Khi nào không cần distributed lock?

Distributed lock thêm độ phức tạp và cũng có các failure mode riêng. Không dùng nó cho mọi đoạn code.

Có thể chỉ cần local synchronization khi:

- Object chỉ được dùng bởi các thread trong cùng instance.
- Trạng thái chỉ phục vụ cache hiệu năng và mất đi cũng không ảnh hưởng tính đúng đắn.
- Mỗi instance xử lý các key độc lập, không có tài nguyên chung cần bảo vệ.
- Không cần giới hạn tổng request của cả workspace.
- Một thao tác có thể lặp lại an toàn và database đã có unique constraint hoặc idempotency.

Cân nhắc database constraint hoặc queue trước khi dùng lock nếu mục tiêu là chống trùng event. Cân nhắc distributed rate limiter nếu mục tiêu là giới hạn tốc độ toàn cụm. Dùng distributed lock khi thật sự cần một owner thực hiện tác vụ trong một khoảng thời gian, chẳng hạn refresh một installation hoặc chạy một job độc quyền.

## 14. Thiết kế phối hợp theo từng thành phần của Slack service

| Thành phần | Có thể giữ local trong JVM | Nên lưu hoặc phối hợp bên ngoài JVM |
|---|---|---|
| Slack SDK client và HTTP connection pool | Object client và connection pool của instance | Cấu hình/token installation được quản lý tập trung; không dùng client object làm trạng thái điều phối |
| Formatter Block Kit | Formatter stateless, template bất biến | Template version nếu cần rollout/kiểm soát tập trung |
| Channel mapping | Cache local có TTL để tăng tốc | Nguồn mapping chính, quyền và version trong database/config store |
| Token cache | Cache access token cục bộ có TTL nếu có invalidation phù hợp | Token/refresh token, expires_at và installation version trong secret store/database |
| Gửi notification | Semaphore local để giới hạn concurrency của instance | Outbox/queue, idempotency và rate limit theo workspace/method |
| Thread metadata | Cache local ngắn hạn nếu không ảnh hưởng tính đúng đắn | channel, message ts, thread root ts và liên kết event trong database |
| Scheduled report | Formatter và logic tính toán local | Job claim, lịch chạy, idempotency key và trạng thái gửi dùng chung |
| Metrics | Bộ đếm cục bộ được exporter tổng hợp | Không dùng local counter để quyết định quota toàn cụm |

Đặc biệt, cache token local cần có cơ chế invalidation. Nếu một instance refresh token và lưu bản mới, instance khác có thể tiếp tục dùng access token cũ trong cache. Có thể dùng installation version, pub/sub invalidation hoặc TTL ngắn kết hợp đọc lại kho dùng chung khi gặp lỗi xác thực. Không dùng cache để che khuất trạng thái token đã bị revoke.

## 15. Một kiến trúc tham khảo cho nhiều instance

Với một hệ thống thông báo Slack cần mở rộng ngang, một kiến trúc có thể gồm:

- API nghiệp vụ ghi sự kiện và outbox trong cùng transaction.
- Publisher chuyển outbox record sang queue bền vững.
- Worker chạy nhiều instance, nhận message theo workspace/destination partition.
- Installation store giữ token, scopes, expires_at và version.
- Distributed lock hoặc conditional claim điều phối refresh token và các tác vụ độc quyền.
- Distributed rate limiter điều tiết request theo workspace và method.
- Slack sender gọi Web API/Slack SDK và trả về response channel/ts.
- Persistence layer lưu trạng thái SENT, RETRY, FAILED hoặc UNKNOWN.
- Dead-letter queue giữ message lỗi cần can thiệp.

~~~mermaid
flowchart TB
    APP[Spring business services] --> DB[(Database<br/>business data + outbox)]
    DB --> PUB[Outbox publisher]
    PUB --> MQ[(Durable message queue)]
    MQ --> W[Slack workers<br/>multiple JVMs]
    W --> INST[(Installation store<br/>tokens + versions)]
    W --> RL[(Distributed rate limiter)]
    W --> SLACK[Slack Web API]
    SLACK --> W
    W --> DB
    W --> DLQ[(Dead-letter queue)]
~~~

Không phải mọi module đều cần Redis, queue và distributed lock ngay từ đầu. Bắt đầu từ yêu cầu thực tế: một instance có thể dùng local concurrency control; khi mở rộng nhiều instance, chuyển trạng thái cần chia sẻ sang database hoặc queue; chỉ thêm distributed lock/rate limiter khi có bài toán phối hợp cụ thể.

## 16. Kiểm thử hành vi nhiều instance

Kiểm thử unit test trong một JVM không chứng minh hệ thống phối hợp đúng khi chạy nhiều instance. Cần kiểm tra với ít nhất hai worker/process cùng truy cập trạng thái dùng chung.

Các kịch bản nên có:

1. Hai instance cùng nhận một event: chỉ một outbox record hợp lệ được tạo theo idempotency key.
2. Hai worker claim queue cùng lúc: một công việc không bị hai worker cùng sở hữu trong cùng lease.
3. Lease hết hạn khi worker cũ còn chạy: worker cũ không thể ghi kết quả sau khi owner mới đã nhận quyền, nhờ version/fencing.
4. Hai instance cùng refresh một installation: chỉ một lần refresh được commit; worker còn lại đọc token mới.
5. Instance A nhận 429: instance B cũng tôn trọng thời điểm retry chung.
6. Scale từ một lên nhiều instance: tổng request không vượt policy rate limiter đã đặt.
7. Scheduler chạy trên nhiều replica: một kỳ báo cáo không tạo nhiều event ngoài ý muốn.
8. Worker restart sau khi Slack đã nhận message nhưng trước khi lưu response: event chuyển trạng thái đối soát, không retry mù.
9. Redis/database tạm thời không sẵn sàng: hệ thống fail closed cho thao tác cần phối hợp hoặc đưa message vào queue, không âm thầm quay lại limiter local rồi vượt quota.
10. Token cache của instance cũ được invalidated sau refresh hoặc reinstall.
11. Queue giao lại message sau khi consumer mất kết nối: handler idempotent và trạng thái gửi được kiểm tra.
12. Metrics cho thấy tổng lưu lượng của mọi instance, không chỉ từng JVM riêng lẻ.

Có thể dùng Testcontainers cho Redis, database hoặc broker để kiểm thử cơ chế thật. Một test đơn vị với mock lock không xác nhận được hành vi lease, atomic script, transaction isolation hoặc redelivery của broker.

## 17. Checklist trước khi scale Slack service

- [ ] Đã xác định rõ trạng thái nào chỉ cần thread-safe trong một JVM và trạng thái nào phải dùng chung toàn cụm.
- [ ] Không dùng static field, AtomicInteger hoặc ConcurrentHashMap local để tuyên bố đã có quota toàn workspace.
- [ ] Event gửi Slack có ID/idempotency key và unique constraint phù hợp.
- [ ] Queue/outbox lưu công việc cần tồn tại qua restart.
- [ ] Scheduled job có cơ chế claim hoặc idempotency để tránh chạy trùng.
- [ ] Token rotation được điều phối theo installation; token mới được ghi nhất quán.
- [ ] Token cache có version hoặc cơ chế invalidation giữa các instance.
- [ ] Rate limiter dùng trạng thái chung theo workspace/API method khi cần giới hạn toàn cụm.
- [ ] HTTP 429 được xử lý theo Retry-After và chia sẻ thời gian chờ giữa các worker.
- [ ] Distributed lock có owner token, lease, release có kiểm tra owner và fencing/version khi cần.
- [ ] Không giữ database lock trong lúc chờ HTTP request Slack.
- [ ] Timeout sau thao tác gửi được xử lý như kết quả chưa xác định khi có khả năng Slack đã nhận message.
- [ ] Đã kiểm thử đồng thời với nhiều process, restart, lease hết hạn và redelivery.
- [ ] Metrics và log tổng hợp theo workspace/destination mà không làm lộ token hoặc webhook URL.

Bộ nhớ JVM là công cụ đúng cho đồng bộ giữa các thread của một instance. Khi Slack service chạy nhiều instance, mọi giả định về một lock, counter, cache hay scheduler duy nhất đều cần được xem xét lại. Hãy giữ local synchronization cho dữ liệu cục bộ, dùng database hoặc queue cho trạng thái bền vững và idempotency, rồi bổ sung distributed lock hoặc rate limiter khi cần phối hợp toàn cụm. Cách phân chia này giúp Java Slack SDK hoạt động ổn định khi scale, restart và xử lý nhiều thông báo cùng lúc.
