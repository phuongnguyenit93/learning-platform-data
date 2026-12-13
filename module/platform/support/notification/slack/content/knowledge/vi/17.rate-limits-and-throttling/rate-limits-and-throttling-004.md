# Giới hạn tốc độ, số lời gọi đồng thời và kích thước hàng chờ

Một hệ thống thông báo Slack cho Java/Spring có thể phát sinh nhiều cảnh báo trong cùng một thời điểm: deployment hàng loạt, incident ảnh hưởng nhiều service hoặc một đợt lỗi khiến hàng trăm sự kiện được tạo ra. Nếu worker gửi tất cả ngay lập tức, Slack có thể trả HTTP 429, người dùng nhận quá nhiều message và hàng đợi nội bộ tăng nhanh hơn khả năng xử lý.

Cần điều phối ba đại lượng riêng biệt:

- **Tốc độ gửi (rate)**: số request hoặc message được bắt đầu trong một khoảng thời gian.
- **Số lời gọi đồng thời (concurrency)**: số HTTP request đang chờ phản hồi tại cùng một thời điểm.
- **Kích thước hàng chờ (queue capacity)**: số công việc được giữ lại để chờ xử lý.

Ba đại lượng này có liên quan nhưng không thay thế nhau. Giới hạn concurrency không tự bảo đảm rate limit; tăng queue không làm tăng tốc độ Slack chấp nhận message; tăng số worker cũng không tạo thêm quota của workspace.

Bài học này trình bày cách đọc giới hạn của Slack, thiết kế bộ điều tiết theo workspace, method và channel, sử dụng Java Slack SDK `AsyncMethodsClient`, giới hạn số lời gọi đồng thời và chọn kích thước hàng chờ phù hợp. Các ví dụ tập trung vào Incoming Webhooks, Web API và worker gửi thông báo trong ứng dụng Java/Spring.

## 1. Phân biệt rate limit, concurrency và queue capacity

Ba khái niệm cần được thiết kế độc lập:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Rate limit | Trong một giây hoặc một phút được bắt đầu bao nhiêu request? | Không gửi dồn dập vào cùng một channel |
| Concurrency limit | Có bao nhiêu request được phép đang chạy cùng lúc? | Tối đa 8 HTTP call đang chờ Slack |
| Queue capacity | Có thể giữ tối đa bao nhiêu công việc đang chờ? | Outbox có thể chứa 2.000 delivery job chưa xử lý |

Ví dụ, worker có 20 thread nhưng chỉ được gửi một message mỗi giây vào một channel. Nếu cả 20 thread cùng gọi `chat.postMessage` tới channel đó, hệ thống vẫn có thể vượt giới hạn dù concurrency đã được cấu hình rõ ràng.

Ngược lại, nếu rate limiter cho phép bắt đầu 10 request/giây nhưng HTTP response mất 5 giây, số request đang chạy có thể tăng rất lớn nếu không có semaphore hoặc giới hạn worker.

Queue capacity giải quyết một vấn đề khác: khi lượng công việc đến nhanh hơn lượng Slack chấp nhận, hệ thống cần nơi lưu công việc chờ. Hàng chờ phải có giới hạn để backlog không tăng vô hạn và làm cạn bộ nhớ, database hoặc dung lượng broker.

Một thiết kế tốt cần cả ba lớp:

~~~text
Business events
      |
      v
Durable outbox / queue
      |
      v
Bounded worker concurrency
      |
      v
Rate limiter
  | workspace + API method
  | channel + message posting
      |
      v
Slack Web API / Incoming Webhooks
~~~

Hàng chờ lưu công việc bền vững; worker giới hạn số công việc được xử lý song song; rate limiter quyết định thời điểm được phép bắt đầu request.

## 2. Các phạm vi rate limit của Slack

Không có một con số duy nhất áp dụng cho tất cả API của Slack. Giới hạn phụ thuộc vào tính năng và API method.

### 2.1. Giới hạn theo Web API method và workspace

Slack đánh giá request Web API theo phạm vi **app + workspace + API method**. Các method được chia thành các tier:

| Tier | Mức giới hạn tham khảo của Slack | Đặc điểm |
|---|---:|---|
| Tier 1 | 1+ request/phút | Dùng cho method có giới hạn thấp |
| Tier 2 | 20+ request/phút | Cho phép nhiều request hơn |
| Tier 3 | 50+ request/phút | Thường dùng cho method đọc collection và phân trang |
| Tier 4 | 100+ request/phút | Quota cao hơn |
| Special Tier | Tùy method | Có quy tắc riêng, cần đọc tài liệu method |

Các con số trên là mức tham khảo tối thiểu được Slack công bố cho từng tier, không phải cam kết rằng mọi workspace luôn có đúng một hạn mức cố định. Slack có thể điều chỉnh giới hạn và burst tolerance.

Ví dụ:

- `conversations.info` có thể có tier riêng.
- `conversations.list` có tier riêng.
- `chat.postMessage` thuộc Special Tier với giới hạn gửi message đặc thù.
- `chat.update` có tier riêng khác với việc gửi message mới.

Không lấy giới hạn của một method áp dụng cho tất cả method khác. Khi dùng một API mới, kiểm tra phần **Rate Limits** trong trang tài liệu method tương ứng.

### 2.2. Giới hạn khi gửi message

Slack nêu mức gửi thông thường:

- Khoảng **1 message/giây/channel** cho việc đăng message.
- Có thể chấp nhận burst ngắn vượt mức này, nhưng không bảo đảm mọi message trong burst đều được lưu hoặc hiển thị.
- `chat.postMessage` còn chịu giới hạn tổng thể ở cấp workspace.
- Incoming Webhooks cũng có mức gửi thông thường khoảng **1 message/giây**.

Do đó, không nên thiết kế worker dựa trên khả năng burst. Hãy coi burst tolerance là vùng đệm của nền tảng, không phải quota có thể khai thác liên tục.

Nếu một ứng dụng gửi tới nhiều channel, có thể xử lý song song giữa các channel trong giới hạn tổng thể của workspace. Nhưng nhiều worker cùng gửi tới một channel vẫn cần chia sẻ một bộ điều tiết theo channel.

### 2.3. Giới hạn phụ thuộc loại app

Tài liệu Slack cũng nêu một số khác biệt theo cách phân phối app. Ví dụ, app không được niêm yết và không được Slack Marketplace phê duyệt có thể chịu Tier 1 đối với một số Web API method; có giới hạn riêng cho số message trả về từ `conversations.history` và `conversations.replies`. Internal app và Marketplace-approved app không chịu cùng điều kiện đó.

Vì vậy, khi ước lượng throughput, cần xác định loại cài đặt app và đọc tài liệu method hiện hành. Không dùng kết quả thử nghiệm từ một workspace để khẳng định quota của mọi workspace khác.

## 3. Hiểu HTTP 429 và Retry-After

Khi vượt giới hạn của HTTP-based API, bao gồm Web API và Incoming Webhooks, Slack có thể trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json
~~~

`Retry-After` cho biết số giây cần chờ trước khi thử lại. Ví dụ `Retry-After: 30` nghĩa là đợi ít nhất 30 giây theo chỉ dẫn của Slack.

Đối với Web API, khi một method bị rate limit ở workspace cụ thể:

- Tạm dừng request tới method đó cho workspace tương ứng.
- Không mặc định dừng tất cả API method của workspace.
- Không mặc định dừng cùng method ở workspace khác.
- Sau thời điểm được chỉ định, cho phép worker tiếp tục gửi có kiểm soát.

Đây là điểm quan trọng khi xây dựng bộ điều tiết phân tán. Nếu `conversations.info` bị rate limit ở workspace A, không nên chặn `chat.postMessage` ở workspace B chỉ vì hai request đi qua cùng một worker pool.

Đối với gửi message, vẫn cần bộ điều tiết riêng theo channel vì giới hạn posting message có quy tắc đặc thù ở cấp channel và workspace.

### 3.1. Không retry ngay khi nhận 429

Sai:

~~~java
while (true) {
    try {
        sendToSlack();
        break;
    } catch (RateLimitedException ex) {
        // Retry ngay lập tức
    }
}
~~~

Vòng lặp trên tiếp tục tạo request trong khi Slack đang yêu cầu chờ. Nó làm tăng tải và có thể khiến thời gian bị rate limit kéo dài.

Đúng hơn là:

1. Đọc `Retry-After`.
2. Tính thời điểm được gửi lại.
3. Lưu `available_at` của job.
4. Giải phóng worker hiện tại.
5. Xử lý các job khác đủ điều kiện.
6. Chỉ claim job này khi đã tới thời điểm được phép.

Không dùng `Thread.sleep()` trong mỗi worker để chờ hàng chục giây. Hãy lưu lịch retry vào database/queue để thread được giải phóng.

## 4. Thiết kế bộ điều tiết theo nhiều phạm vi

Một hệ thống gửi Slack nên áp dụng nhiều lớp rate limiter thay vì một bộ đếm toàn cục.

### 4.1. Bucket theo workspace và API method

Key của bucket có thể là:

~~~text
appId : workspaceId : apiMethod
~~~

Ví dụ:

~~~text
support-notifier:T012ABCDEF:conversations.info
support-notifier:T012ABCDEF:chat.postMessage
support-notifier:T098XYZ123:chat.postMessage
~~~

Mỗi bucket giữ:

- Số request đã bắt đầu trong cửa sổ thời gian.
- Thời điểm được phép gửi tiếp.
- Thời điểm hết hiệu lực của rate limit do Slack trả về.
- Trạng thái đang bị tạm dừng hay hoạt động bình thường.

Khi nhận HTTP 429 từ một method ở một workspace, cập nhật `not_before` của đúng bucket. Các worker khác cũng phải nhìn thấy thời điểm này.

### 4.2. Bucket theo channel cho message posting

Đối với `chat.postMessage` và Incoming Webhooks, thêm một lớp giới hạn theo channel/destination:

~~~text
workspaceId : channelId
~~~

Ví dụ:

~~~text
T012ABCDEF:C01SUPPORT
T012ABCDEF:C02PAYMENT
T098XYZ123:C01SUPPORT
~~~

Hai job cùng channel phải được xếp lịch để không bắt đầu gửi quá gần nhau. Job gửi tới channel khác có thể chạy song song nếu vẫn nằm trong giới hạn tổng thể của workspace.

Với Incoming Webhooks, URL webhook đã gắn với channel khi được tạo. Ứng dụng có thể lưu `destination_key` tương ứng với channel và áp dụng limiter theo destination đó.

Không chỉ dựa vào URL webhook để phân biệt đích. Dùng workspace ID và destination key do ứng dụng quản lý; webhook URL là secret, không nên trở thành khóa log hoặc metric.

### 4.3. Kết hợp giới hạn tổng thể và giới hạn riêng

Mỗi request gửi message cần vượt qua cả hai điều kiện:

1. Workspace còn quota gửi message.
2. Channel đích đã tới thời điểm được gửi tiếp.

Nếu một trong hai điều kiện chưa thỏa, job phải chờ.

~~~text
                  Message job
                      |
                      v
            Workspace message bucket
                      |
               allowed now?
                 /       \
               no         yes
               |           |
             wait          v
                  Channel bucket
                      |
               allowed now?
                 /       \
               no         yes
               |           |
             wait          v
                    Send to Slack
~~~

Không tăng tốc độ bằng cách tạo nhiều `MethodsClient` hoặc nhiều worker. Các client và worker vẫn đang gửi thay mặt cùng app/workspace và chịu giới hạn nền tảng tương ứng.

## 5. Rate limiter dạng token bucket và leaky bucket

Có nhiều thuật toán điều tiết. Hai cách thường gặp là token bucket và leaky bucket.

### 5.1. Token bucket

Token bucket có một số token hữu hạn. Mỗi request cần lấy một token trước khi gửi. Token được bổ sung theo tốc độ cấu hình cho tới mức tối đa.

Ví dụ:

- Bucket chứa tối đa 5 token.
- Mỗi giây bổ sung 1 token.
- Một request tiêu thụ 1 token.
- Khi bucket hết token, request phải chờ.

Token bucket cho phép burst ngắn vì bucket có thể tích lũy token khi không có request. Đây là cách phù hợp khi hệ thống muốn xử lý burst có giới hạn nhưng vẫn duy trì tốc độ trung bình.

Tuy nhiên, không nên đặt burst capacity lớn chỉ vì Slack cho phép burst trong thời gian ngắn. Nền tảng không công bố toàn bộ burst threshold và có thể thay đổi. Dùng cấu hình thận trọng, có khoảng đệm dưới giới hạn công bố.

### 5.2. Leaky bucket

Leaky bucket đưa request vào một hàng đợi và giải phóng chúng theo tốc độ ổn định.

Ví dụ, một channel chỉ được gửi một message mỗi giây:

~~~text
Incoming jobs: A B C D E
       |
       v
  Channel queue
       |
       | 1 message/second
       v
    A -> B -> C -> D -> E
~~~

Leaky bucket phù hợp với thông báo Slack vì nó làm phẳng burst, giúp channel không bị nhận quá nhiều message trong một thời gian ngắn.

### 5.3. Chọn thuật toán

| Nhu cầu | Cách phù hợp |
|---|---|
| Cho phép burst nhỏ, giới hạn tốc độ trung bình | Token bucket |
| Gửi đều theo từng khoảng thời gian | Leaky bucket hoặc paced queue |
| Tuân thủ `Retry-After` | Cooldown/not-before theo bucket |
| Nhiều instance dùng chung quota | Bộ đếm phân tán hoặc datastore dùng chung |
| Thứ tự message trong một incident | Queue tuần tự theo incident/thread |

Có thể kết hợp các cách: token bucket ở cấp workspace, paced queue ở cấp channel và cooldown khi Slack trả 429.

## 6. Giới hạn số lời gọi đồng thời

Rate limit điều khiển tốc độ bắt đầu request. Concurrency limit điều khiển số request đang chờ phản hồi.

Nếu một worker gửi request tới Slack và response mất 2 giây, request đó chiếm một vị trí concurrency trong khoảng thời gian đó. Khi nhiều request chậm cùng lúc, thread pool và HTTP connection pool có thể bị chiếm hết.

Dùng semaphore hoặc giới hạn thread pool để kiểm soát số request đang chạy.

Ví dụ:

~~~java
import java.util.concurrent.Semaphore;

public class SlackConcurrencyGate {
    private final Semaphore permits;

    public SlackConcurrencyGate(int maxConcurrentCalls) {
        if (maxConcurrentCalls < 1) {
            throw new IllegalArgumentException(
                "maxConcurrentCalls must be positive"
            );
        }
        this.permits = new Semaphore(maxConcurrentCalls);
    }

    public void execute(Runnable action) throws InterruptedException {
        permits.acquire();
        try {
            action.run();
        } finally {
            permits.release();
        }
    }
}
~~~

Đây là ví dụ minh họa cho một JVM. Với nhiều instance, semaphore cục bộ không giới hạn tổng concurrency của toàn cluster. Nếu cần quota toàn cluster, dùng worker pool được phân vùng hoặc distributed semaphore có lease.

Không giữ permit trong lúc job đang chờ `Retry-After`. Chỉ giữ permit trong thời gian request thực sự đang được thực hiện.

### 6.1. Tính concurrency từ throughput và latency

Có thể dùng định luật Little để ước lượng số request đang hoạt động:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình, tính bằng request/giây.
- \(W\): thời gian trung bình từ lúc bắt đầu đến khi hoàn tất, tính bằng giây.

Ví dụ, nếu worker gửi trung bình 4 request/giây và thời gian phản hồi trung bình là 0,5 giây:

\[
L = 4 \times 0.5 = 2
\]

Số request đang chạy trung bình khoảng 2. Có thể cấu hình concurrency cao hơn một chút để hấp thụ dao động latency, nhưng không nên tăng vô hạn.

Đây chỉ là phép ước lượng cho tải ổn định. Khi có burst, timeout hoặc rate limit, cần quan sát p95/p99 latency và queue age để điều chỉnh.

### 6.2. Concurrency không thay thế channel pacing

Giả sử có 10 worker và semaphore cho phép 10 request đồng thời. Nếu cả 10 request cùng gửi tới một channel, giới hạn concurrency vẫn không bảo đảm cách nhau một giây.

Cần kết hợp:

- Semaphore toàn bộ sender để giới hạn HTTP calls đang chạy.
- Workspace limiter để tuân thủ quota tổng.
- Channel limiter để giãn các message cùng đích.
- Queue theo key nếu cần bảo đảm thứ tự.

## 7. Dùng AsyncMethodsClient của Java Slack SDK

Java Slack SDK cung cấp hai client chính cho Web API:

| Client | Cách hoạt động | Rate limit support |
|---|---|---|
| `MethodsClient` | Gọi đồng bộ, request được gửi ngay | Không chủ động xếp hàng theo rate limit |
| `AsyncMethodsClient` | Gọi bất đồng bộ, trả `CompletableFuture` | Có queue nội bộ và hỗ trợ rate limit |

`AsyncMethodsClient` có thể trì hoãn request để giảm khả năng vượt giới hạn dựa trên metrics mà SDK ghi nhận. Đây là lựa chọn hữu ích cho ứng dụng gửi nhiều API call.

Queue nội bộ của SDK là lớp điều phối request Web API trong tiến trình. Không xem nó là outbox hoặc broker bền vững của ứng dụng: job nghiệp vụ vẫn cần được lưu ở database/queue trước khi gửi, đồng thời cần theo dõi `current_queue_size` để tránh đẩy quá nhiều công việc vào client.

Ví dụ:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.util.concurrent.CompletableFuture;

public class SlackAsyncSender {
    private final AsyncMethodsClient methods;

    public SlackAsyncSender(Slack slack, String botToken) {
        this.methods = slack.methodsAsync(botToken);
    }

    public CompletableFuture<ChatPostMessageResponse> send(
            String channelId,
            String text
    ) {
        return methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );
    }
}
~~~

`CompletableFuture` được hoàn tất khi SDK nhận được response hoặc lỗi. Không gọi `join()` ngay trong worker nếu mục tiêu là xử lý bất đồng bộ; có thể gắn callback hoặc tích hợp với pipeline xử lý hiện có.

### 7.1. SDK tự retry HTTP 429

Theo cấu hình mặc định, các request qua `AsyncMethodsClient` được xếp hàng và tự động retry khi nhận HTTP 429. SDK đọc `Retry-After` để chờ trước khi thử lại.

Nếu dùng cơ chế này, không thêm một vòng retry 429 thứ hai ở tầng service mà không tính tổng số lần thử. Nếu vừa để SDK retry vừa để worker retry, một job có thể bị chờ hai lần hoặc tạo retry lồng nhau.

### 7.2. Tự xử lý HTTP 429

Nếu muốn worker tự quyết định retry, có thể cấu hình:

~~~java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
~~~

Khi bật `rejectRateLimitedCalls`, HTTP 429 làm future hoàn tất exceptionally. SDK vẫn giữ queueing và proactive rate limiting của `AsyncMethodsClient`; tùy chọn này thay đổi cách xử lý response 429, không tắt toàn bộ cơ chế xếp hàng.

Có thể lấy header `Retry-After` từ exception:

~~~java
import com.slack.api.methods.MethodsCompletionException;
import com.slack.api.methods.SlackApiException;

import java.util.concurrent.CompletionException;

future.whenComplete((response, failure) -> {
    if (failure == null) {
        if (response.isOk()) {
            markSent(response.getTs());
        } else {
            handleSlackApiError(response.getError());
        }
        return;
    }

    Throwable cause = failure instanceof CompletionException
        ? failure.getCause()
        : failure;

    if (cause instanceof MethodsCompletionException completionFailure) {
        SlackApiException apiException =
            completionFailure.getSlackApiException();

        if (apiException != null
                && apiException.getResponse().code() == 429) {
            String retryAfter =
                apiException.getResponse().header("Retry-After");

            scheduleRetry(retryAfter);
            return;
        }
    }

    handleTransportFailure(cause);
});
~~~

Các hàm `markSent`, `handleSlackApiError`, `scheduleRetry` và `handleTransportFailure` là logic do ứng dụng định nghĩa. Cần xử lý thêm trường hợp response HTTP thành công nhưng JSON có `ok: false`; đó là lỗi nghiệp vụ API, không phải HTTP 429.

Chọn một nơi chịu trách nhiệm retry để tránh hai lớp cùng thực hiện. Nếu SDK tự retry, tầng worker cần biết future có thể chỉ hoàn tất sau thời gian chờ. Nếu ứng dụng tự retry, cần lưu `available_at` và giải phóng worker trong thời gian chờ.

## 8. MetricsDatastore và giới hạn trong môi trường nhiều instance

`AsyncMethodsClient` sử dụng metrics để theo dõi lưu lượng. Java Slack SDK cung cấp `MetricsDatastore`; mặc định là implementation trong bộ nhớ JVM.

Các số liệu có thể bao gồm:

| Metric | Ý nghĩa |
|---|---|
| `all_completed_calls` | Tổng số request đã hoàn tất theo method |
| `successful_calls` | Số response có `ok: true` |
| `unsuccessful_calls` | Số response có `ok: false` |
| `failed_calls` | Số request thất bại do exception hoặc I/O |
| `current_queue_size` | Số request hiện có trong queue theo method/channel |
| `last_minute_requests` | Số request trong 60 giây gần nhất |
| `rateLimitedMethods` | Method/channel đang bị giới hạn và thời điểm được gợi ý bởi `Retry-After` |

Dùng metrics để biết queue đang tăng, method nào thường bị rate limit và channel nào có lưu lượng cao.

### 8.1. Một JVM

Với một instance Spring Boot, metrics datastore trong bộ nhớ có thể đủ để theo dõi lưu lượng mà SDK tạo ra từ instance đó.

~~~java
SlackConfig config = new SlackConfig();
Slack slack = Slack.getInstance(config);

AsyncMethodsClient methods = slack.methodsAsync(botToken);
~~~

### 8.2. Nhiều JVM hoặc nhiều pod

Nếu cùng một Slack app/workspace được gửi từ nhiều instance, mỗi JVM có thể không nhìn thấy toàn bộ lưu lượng của các JVM khác nếu chỉ dùng datastore cục bộ.

Có hai cách tiếp cận:

- Cấu hình số node để SDK tính toán thận trọng hơn khi chia quota giữa các instance.
- Dùng `RedisMetricsDatastore` hoặc datastore dùng chung để thống nhất metrics giữa các node.

Ví dụ khai báo số node:

~~~java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.MemoryMetricsDatastore;

SlackConfig config = new SlackConfig();

// Ví dụ ứng dụng chạy cùng app trên 3 node.
config.getMethodsConfig().setMetricsDatastore(
    new MemoryMetricsDatastore(3)
);

Slack slack = Slack.getInstance(config);
~~~

Ví dụ dùng Redis:

~~~java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.RedisMetricsDatastore;
import redis.clients.jedis.JedisPool;

SlackConfig config = new SlackConfig();
JedisPool jedis = new JedisPool("redis-host");

config.getMethodsConfig().setMetricsDatastore(
    new RedisMetricsDatastore("support-notifier", jedis)
);

Slack slack = Slack.getInstance(config);
~~~

Quản lý vòng đời `JedisPool` theo Spring bean và đóng pool khi ứng dụng dừng. Cấu hình Redis cần được chia sẻ đúng phạm vi app/workspace và có khả năng chịu lỗi theo tiêu chuẩn vận hành của hệ thống.

Dùng một metrics datastore chung khi nhiều instance cần phối hợp quota. Chỉ đặt `MemoryMetricsDatastore(3)` không có nghĩa ba JVM đang chia sẻ cùng một bộ nhớ; tham số node giúp SDK tính đến số node theo cơ chế của nó, còn Redis cung cấp datastore dùng chung.

### 8.3. Phạm vi executor name

Các MethodsClient chia sẻ cùng executor name có thể dùng chung cấu hình rate limit và metrics. Nếu một nhóm client cần chính sách độc lập, có thể cấu hình executor name riêng theo API của phiên bản SDK.

Không tạo executor name riêng cho từng request hoặc từng message. Điều đó làm phân mảnh thống kê và khiến limiter không nhìn thấy lưu lượng chung của cùng một workspace.

## 9. Giới hạn hàng chờ và backpressure

Queue không nên tăng vô hạn. Khi producer tạo job nhanh hơn tốc độ Slack xử lý, backlog sẽ tăng.

Ví dụ:

- Producer tạo 100 job/giây.
- Worker chỉ có thể gửi 20 job/giây.
- Backlog tăng thêm 80 job/giây.

Nếu kéo dài 10 phút, số job chờ tăng khoảng 48.000. Nếu queue chỉ nằm trong heap JVM, hệ thống có thể hết bộ nhớ; nếu nằm trong database, thời gian chờ và dung lượng lưu trữ tăng.

**Backpressure** là cơ chế khiến hệ thống phản ứng khi consumer không theo kịp producer. Mục tiêu là kiểm soát tải trước khi tài nguyên cạn.

Các biện pháp thường dùng:

- Dùng outbox/database hoặc broker bền vững thay cho queue in-memory không giới hạn.
- Giới hạn số job worker claim trong mỗi batch.
- Giới hạn queue nội bộ của executor.
- Dừng nhận hoặc trì hoãn job mới khi backlog vượt ngưỡng.
- Gộp các cảnh báo trùng lặp.
- Áp dụng TTL hoặc thời hạn hữu ích cho thông báo.
- Phân loại ưu tiên để job quan trọng không bị thông báo định kỳ chiếm chỗ.

Không dùng queue capacity lớn để che giấu việc worker có throughput thấp hơn producer trong thời gian dài.

## 10. Ước lượng kích thước queue

Có thể bắt đầu từ tốc độ đến, tốc độ xử lý và thời gian burst dự kiến.

Gọi:

- \(\lambda\): tốc độ job đến, tính bằng job/giây.
- \(\mu\): tốc độ xử lý thực tế, tính bằng job/giây.
- \(T\): thời gian burst, tính bằng giây.
- \(B\): backlog cần chứa.

Nếu tốc độ đến trong thời gian burst cao hơn tốc độ xử lý:

\[
B \approx \max(0, \lambda - \mu) \times T
\]

Ví dụ:

- Tốc độ job đến trong burst: 12 job/giây.
- Worker xử lý: 5 job/giây.
- Burst kéo dài 60 giây.

\[
B = (12 - 5) \times 60 = 420
\]

Queue cần chứa ít nhất khoảng 420 job để hấp thụ burst này, chưa tính backlog có sẵn và phần dự phòng.

Sau khi burst kết thúc, nếu tốc độ đến bình thường là 2 job/giây và worker vẫn xử lý 5 job/giây, phần backlog 420 job cần khoảng:

\[
T_{drain} = \frac{420}{5 - 2} = 140 \text{ giây}
\]

Nếu tốc độ đến bình thường vẫn bằng hoặc lớn hơn tốc độ xử lý, backlog sẽ không tự giảm. Khi đó cần tăng năng lực xử lý trong giới hạn Slack, giảm số notification tạo ra hoặc áp dụng aggregation/coalescing.

### 10.1. Tính dung lượng theo bộ nhớ

Nếu queue nằm trong memory, cần ước lượng kích thước trung bình của một job sau khi deserialize, bao gồm object overhead, chuỗi, payload và metadata.

Ví dụ:

- Trung bình một job chiếm 4 KB trong heap.
- Queue capacity là 2.000 job.
- Dung lượng payload ước tính khoảng 8 MB, chưa tính object overhead và cấu trúc queue.

Không lấy kích thước JSON trên wire làm kích thước heap chính xác. Object Java thường tốn thêm bộ nhớ. Với queue lớn hoặc payload nhiều Block Kit, đo bằng profiler hoặc load test.

Với outbox/database, cần tính thêm dung lượng index, transaction log, thời gian lưu job đã gửi và chi phí dọn dẹp. Có thể partition hoặc archive lịch sử theo chính sách lưu trữ.

### 10.2. Đặt ngưỡng cảnh báo

Không chỉ quan sát số lượng job. Nên theo dõi:

- Số job `PENDING` và `RETRY_WAIT`.
- Tuổi của job chờ lâu nhất.
- Tốc độ job đến và tốc độ job hoàn tất.
- Số job `BLOCKED`, `FAILED`, `UNKNOWN`.
- Dung lượng database/broker.
- Số lần executor từ chối task.
- Thời gian chờ trong queue và latency của Slack API.

Một queue 1.000 job có thể chấp nhận được nếu được xử lý trong vài giây; queue 100 job có thể là sự cố nếu job quan trọng đã chờ 20 phút. Queue age thường phản ánh trải nghiệm thực tế tốt hơn chỉ số queue depth.

## 11. Giới hạn executor và thread pool trong Spring

Với worker tự quản lý, dùng thread pool có queue capacity hữu hạn. Ví dụ:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.ThreadPoolExecutor;

@Configuration
public class SlackWorkerExecutorConfiguration {

    @Bean("slackWorkerExecutor")
    public ThreadPoolTaskExecutor slackWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-worker-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);

        executor.initialize();
        return executor;
    }
}
~~~

Các con số `4`, `8` và `200` chỉ là ví dụ ban đầu, không phải cấu hình tối ưu cho mọi hệ thống. Cần xác định từ throughput thực tế, latency, giới hạn Slack, tài nguyên JVM và số instance đang chạy.

Khi queue executor đầy, `AbortPolicy` từ chối task bằng exception. Tầng gọi cần bắt rejection và giữ job trong outbox/queue bền vững để thử lại sau. Không bắt exception rồi bỏ qua job.

Không dùng `CallerRunsPolicy` một cách vô thức trong luồng HTTP nghiệp vụ. Khi pool đầy, policy này có thể khiến thread gọi trực tiếp chạy tác vụ gửi Slack, làm request nghiệp vụ bị kéo dài.

Nếu đã có outbox bền vững, executor nội bộ chỉ nên chứa một lượng nhỏ job đã claim. Không claim hàng nghìn job từ database rồi đưa vào một executor chỉ có vài thread; lease có thể hết hạn trước khi job được xử lý.

## 12. Ưu tiên và gộp thông báo để giảm tải

Không phải mọi sự kiện đều cần một message Slack riêng. Khi hệ thống có nhiều sự kiện tương tự, có thể gộp hoặc cập nhật thông báo.

Ví dụ, thay vì gửi 100 message cho 100 lần health check thất bại:

~~~text
Service payment-api gặp lỗi
  - 10:01:02 timeout
  - 10:01:03 timeout
  - 10:01:04 timeout
  ...
  - 10:02:41 timeout
~~~

Có thể gửi một thông báo tổng hợp:

~~~text
:warning: payment-api đang gặp lỗi kết nối
Số lần thất bại trong 2 phút: 100
Trạng thái: Đang được xử lý
Dashboard: https://status.example.com/payment-api
~~~

Các kỹ thuật giảm tải:

- **Deduplication**: cùng một incident và cùng trạng thái chỉ tạo một notification trong một cửa sổ thời gian.
- **Coalescing**: gộp nhiều sự kiện thành một bản tóm tắt.
- **Debounce**: đợi một khoảng ngắn để xem lỗi có tự hồi phục trước khi gửi.
- **Throttling**: chỉ gửi một thông báo cho cùng nhóm sự kiện trong một khoảng thời gian.
- **Update message**: cập nhật message gốc nếu nghiệp vụ phù hợp và app có quyền `chat:write`.
- **Priority queue**: ưu tiên incident nghiêm trọng hơn báo cáo định kỳ.

Không gộp các sự kiện có ý nghĩa nghiệp vụ khác nhau. Ví dụ, cảnh báo “service bắt đầu lỗi” và “service đã phục hồi” cần được biểu diễn rõ ràng; nếu gộp sai, người nhận có thể bỏ lỡ trạng thái cuối cùng.

## 13. Điều phối riêng cho Incoming Webhooks và Web API

Hai transport có cách xác thực khác nhau nhưng đều cần pacing và backpressure.

| Tiêu chí | Web API | Incoming Webhooks |
|---|---|---|
| Credential | Bot token | Webhook URL |
| Đích | Channel/conversation ID trong request | Channel gắn với webhook |
| Rate control | Theo method/workspace và channel khi gửi message | Theo webhook destination/channel |
| HTTP 429 | Đọc `Retry-After` | Đọc `Retry-After` |
| AsyncMethodsClient | Có | Không; webhook cần HTTP client riêng |
| Kết quả gửi | JSON có `ok`, thường có `ts` | Thường là body `ok` |
| Retry | Phân loại response và lỗi transport | Phân loại HTTP status và body |

Với Web API, có thể tận dụng `AsyncMethodsClient` để SDK hỗ trợ queue và rate limit cho API methods.

Với Incoming Webhooks, xây dựng sender riêng:

1. Lấy webhook URL theo destination key từ secret store.
2. Kiểm tra limiter của destination.
3. Gửi HTTP POST qua HTTP client dùng chung.
4. Kiểm tra status code và response body.
5. Nếu nhận 429, đọc `Retry-After` và lên lịch lại.
6. Nếu nhận lỗi credential/webhook bị thu hồi, chuyển job sang trạng thái cần sửa cấu hình.

Không đưa webhook URL vào log hoặc metric label. Không fallback sang một webhook khác khi URL hiện tại lỗi nếu chưa xác nhận channel đích thay thế.

## 14. Ví dụ điều phối job trong worker

Một worker có thể kiểm tra điều kiện trước khi gửi:

~~~java
public class SlackDeliveryCoordinator {
    private final WorkspaceRateLimiter workspaceLimiter;
    private final ChannelPacer channelPacer;
    private final Semaphore concurrency;
    private final SlackSender sender;

    public SlackDeliveryCoordinator(
            WorkspaceRateLimiter workspaceLimiter,
            ChannelPacer channelPacer,
            Semaphore concurrency,
            SlackSender sender
    ) {
        this.workspaceLimiter = workspaceLimiter;
        this.channelPacer = channelPacer;
        this.concurrency = concurrency;
        this.sender = sender;
    }

    public DeliveryDecision trySend(NotificationJob job) {
        if (!workspaceLimiter.isAllowed(
                job.workspaceId(),
                job.apiMethod()
        )) {
            return DeliveryDecision.defer(
                workspaceLimiter.nextAllowedAt(
                    job.workspaceId(),
                    job.apiMethod()
                )
            );
        }

        if (job.isMessagePosting()
                && !channelPacer.isAllowed(
                    job.workspaceId(),
                    job.destinationKey()
                )) {
            return DeliveryDecision.defer(
                channelPacer.nextAllowedAt(
                    job.workspaceId(),
                    job.destinationKey()
                )
            );
        }

        if (!concurrency.tryAcquire()) {
            return DeliveryDecision.deferShortly();
        }

        try {
            sender.send(job);
            return DeliveryDecision.sent();
        } catch (SlackRateLimitedException ex) {
            workspaceLimiter.blockUntil(
                job.workspaceId(),
                job.apiMethod(),
                ex.retryAt()
            );
            return DeliveryDecision.defer(ex.retryAt());
        } finally {
            concurrency.release();
        }
    }
}
~~~

Các interface `WorkspaceRateLimiter`, `ChannelPacer`, `SlackSender`, `NotificationJob`, `DeliveryDecision` và `SlackRateLimitedException` là thành phần ứng dụng tự định nghĩa.

Đoạn code minh họa luồng quyết định đồng bộ. Trong triển khai bất đồng bộ, chỉ giải phóng semaphore khi HTTP request hoàn tất, không phải ngay sau khi tạo `CompletableFuture`. Đồng thời, thao tác kiểm tra và đặt lịch ở limiter phải nguyên tử nếu nhiều worker cùng gửi.

Không claim job quá sớm rồi để job chờ limiter trong thời gian dài. Có thể chọn thời điểm đủ điều kiện trước khi claim, hoặc giữ lease đủ dài và gia hạn có kiểm soát.

## 15. Xử lý khi nhiều instance cùng gửi

Nếu ứng dụng chạy nhiều pod, mỗi pod có limiter cục bộ thì tổng tốc độ gửi có thể vượt quota.

Ví dụ, 4 pod đều cấu hình một channel được gửi 1 message/giây. Nếu mỗi pod không chia sẻ trạng thái, cả hệ thống có thể gửi gần 4 message/giây tới cùng channel.

Các giải pháp:

- Dùng Redis hoặc datastore dùng chung cho limiter.
- Chia quota bảo thủ cho từng node theo số node đang hoạt động.
- Phân vùng channel để chỉ một worker group sở hữu một channel tại một thời điểm.
- Dùng broker partition key theo workspace/channel.
- Kết hợp lease hoặc distributed lock có thời hạn để tránh hai pod cùng gửi vào một channel.

Không dùng distributed lock không có timeout. Nếu worker chết khi đang giữ lock, các worker khác có thể bị chặn mãi mãi. Lease cần có expiry, ownership token và cơ chế gia hạn khi cần.

Với Java Slack SDK, `RedisMetricsDatastore` có thể chia sẻ metrics giữa các node. Tuy nhiên, queue nghiệp vụ và trạng thái delivery vẫn cần được quản lý bền vững riêng; metrics datastore không thay thế outbox hoặc broker.

## 16. Kiểm thử tải và điều chỉnh tham số

Không chọn concurrency và queue capacity chỉ dựa trên số worker. Cần kiểm tra bằng workload gần với thực tế.

Một quy trình thử tải:

1. Tạo channel thử nghiệm và bot/webhook riêng.
2. Sinh workload đều, sau đó tạo burst ngắn.
3. Gửi đồng thời tới một channel và nhiều channel để quan sát khác biệt.
4. Đo tốc độ job đến, tốc độ gửi thành công và latency p50/p95/p99.
5. Theo dõi số HTTP 429 và `Retry-After`.
6. Theo dõi queue depth, queue age và số task bị từ chối.
7. Tăng concurrency từng bước trong khi giữ rate limiter.
8. Dừng thử tải và đo thời gian backlog được xử lý hết.
9. Kiểm tra không có job bị mất khi worker restart.
10. Kiểm tra thông báo trùng khi timeout hoặc redelivery.

Bảng gợi ý theo dõi:

| Chỉ số | Điều cần quan sát |
|---|---|
| `slack_jobs_pending` | Backlog có tăng liên tục không |
| `slack_jobs_oldest_age_seconds` | Job chờ lâu nhất có vượt SLA không |
| `slack_sender_in_flight` | Số HTTP request đang chạy |
| `slack_sender_rejected_total` | Số job không được nhận vào executor |
| `slack_api_429_total` | Tần suất bị rate limit |
| `slack_retry_after_seconds` | Thời gian Slack yêu cầu chờ |
| `slack_delivery_latency_seconds` | Thời gian gửi |
| `slack_delivery_success_total` | Số job gửi thành công |
| `slack_delivery_unknown_total` | Số job có kết quả chưa xác định |

Không tăng worker chỉ vì queue depth cao. Nếu queue tăng do rate limit, thêm worker có thể làm 429 nhiều hơn. Trước tiên xác định bottleneck là quota Slack, latency mạng, concurrency quá thấp, database claim chậm hay payload xử lý quá nặng.

## 17. Các lỗi thiết kế thường gặp

| Cách làm | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ giới hạn thread pool | Nhiều request vẫn có thể bắt đầu quá nhanh | Thêm rate limiter theo workspace/method/channel |
| Chỉ giới hạn rate mà không giới hạn concurrency | Nhiều request chậm tích tụ trong flight | Thêm semaphore hoặc bounded executor |
| Dùng queue không giới hạn | Backlog làm cạn bộ nhớ hoặc storage | Queue capacity hữu hạn và backpressure |
| Dùng limiter cục bộ trên nhiều pod | Tổng tốc độ vượt quota | Datastore dùng chung hoặc chia quota theo node |
| Retry ngay sau 429 | Tiếp tục vi phạm giới hạn | Tôn trọng `Retry-After` |
| Dùng một bucket cho toàn bộ workspace | Method khác bị chặn không cần thiết | Bucket theo app/workspace/method |
| Chỉ dùng bucket theo method cho message | Một channel có thể nhận burst lớn | Thêm bucket theo channel |
| Tăng worker khi queue tăng | Tạo thêm request và nhiều 429 hơn | Phân tích throughput và quota trước |
| Claim quá nhiều job trước khi có permit | Lease hết hạn khi job vẫn chờ | Claim theo batch nhỏ và gia hạn lease |
| Bỏ job khi executor từ chối | Mất thông báo | Giữ job trong outbox/queue bền vững |
| Gộp mọi lỗi thành retry | Lặp vô hạn với lỗi quyền hoặc payload | Phân loại lỗi tạm thời và lỗi cần can thiệp |

## 18. Checklist trước khi triển khai

- [ ] Xác định API method và tier của từng method đang gọi.
- [ ] Áp dụng limiter theo app/workspace/method.
- [ ] Áp dụng pacing theo channel cho message posting.
- [ ] Áp dụng limiter theo destination cho Incoming Webhooks.
- [ ] Đọc và tôn trọng `Retry-After` khi Slack trả HTTP 429.
- [ ] Chọn rõ SDK tự retry hay ứng dụng tự retry.
- [ ] Giới hạn số HTTP request đang chạy đồng thời.
- [ ] Đặt queue capacity hữu hạn.
- [ ] Có backpressure khi queue đầy.
- [ ] Theo dõi queue depth và tuổi job lâu nhất.
- [ ] Dùng metrics datastore phù hợp khi chạy nhiều instance.
- [ ] Không giữ semaphore hoặc thread trong thời gian chờ retry.
- [ ] Không claim nhiều job hơn khả năng xử lý trong thời hạn lease.
- [ ] Có deduplication hoặc aggregation cho sự kiện lặp.
- [ ] Có kiểm thử burst, 429, timeout, restart và redelivery.
- [ ] Không log bot token hoặc Incoming Webhook URL.

## 19. Nguyên tắc triển khai

Tách rate limit, concurrency và queue capacity thành ba cơ chế riêng. Đối với Web API, áp dụng giới hạn theo app/workspace/method và thêm pacing theo channel khi gửi message. Đối với Incoming Webhooks, áp dụng giới hạn theo destination và luôn đọc `Retry-After` nếu nhận HTTP 429.

Trong Java Slack SDK, `AsyncMethodsClient` cung cấp queue nội bộ, metrics và hỗ trợ xử lý rate limit cho Web API. Có thể dùng `MetricsDatastore` trong bộ nhớ cho một JVM hoặc datastore dùng chung như Redis khi cần phối hợp nhiều instance. Nếu tự quản lý retry, cấu hình hành vi HTTP 429 rõ ràng và tránh retry lồng với SDK.

Giữ hàng chờ hữu hạn, đo backlog và queue age, điều chỉnh worker dựa trên throughput thực tế. Khi Slack không thể xử lý nhanh hơn, hãy trì hoãn, gộp hoặc ưu tiên thông báo theo nghiệp vụ. Không tăng concurrency để vượt quota và không bỏ job khi hàng chờ đầy.

## 20. Tài liệu tham khảo chính thức

- [Slack API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [chat.postMessage rate limits and arguments](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Java Slack SDK: Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Java Slack SDK API client installation](https://docs.slack.dev/tools/java-slack-sdk/guides/api-client-setup/)
- [Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Spring Boot task execution and scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html)
