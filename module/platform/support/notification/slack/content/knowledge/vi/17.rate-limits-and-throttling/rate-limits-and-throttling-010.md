# Giới hạn của `AsyncMethodsClient` khi trạng thái rate limit chỉ lưu trong một JVM

## 1. Bối cảnh: rate limit thuộc về Slack app và workspace

`AsyncMethodsClient` của Java Slack SDK giúp điều tiết request Web API bằng hàng đợi và dữ liệu metrics. Tuy nhiên, Slack áp dụng rate limit theo phạm vi **app và workspace**, không theo số lượng JVM, pod hoặc instance mà ứng dụng đang chạy.

Giả sử một Slack app được cài trong workspace `T_SUPPORT`. Ứng dụng Spring Boot chạy ba replica để xử lý thông báo. Dù mỗi replica có một JVM riêng, cả ba đều gửi request dưới cùng danh tính Slack app đến cùng workspace. Slack nhìn tổng lưu lượng của app trong workspace đó; việc chia workload thành ba pod không tạo ra ba quota độc lập.

Điểm này tạo ra một giới hạn quan trọng: nếu mỗi JVM tự giữ bộ đếm rate limit trong heap memory của mình, mỗi replica chỉ nhìn thấy phần lưu lượng mà chính nó đã quan sát. Tổng lưu lượng từ cả cụm có thể vượt ngưỡng Slack dù từng replica nghĩ rằng mình vẫn còn khả năng gửi.

## 2. `AsyncMethodsClient` làm gì?

Java Slack SDK cung cấp hai client chính cho Slack Web API:

| Client | Cách hoạt động | Rate limit |
|---|---|---|
| `MethodsClient` | Gửi request đồng bộ; thread gọi chờ response | Gửi trực tiếp, không dùng queue điều tiết như async client |
| `AsyncMethodsClient` | Trả về `CompletableFuture`; có hàng đợi nội bộ | Dùng metrics để trì hoãn request khi dự đoán lưu lượng đang cao |

`AsyncMethodsClient` không chỉ gọi HTTP bất đồng bộ. Nó theo dõi request đã gửi, queue hiện tại và thời điểm bị rate limit để quyết định khi nào nên gửi request tiếp theo. Khi nhận nhiều công việc cùng lúc, SDK có thể giữ request trong queue và gửi dần thay vì phát một burst lớn đến Slack.

Ví dụ khởi tạo và gửi message:

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.util.concurrent.CompletableFuture;

Slack slack = Slack.getInstance();
AsyncMethodsClient methods = slack.methodsAsync(botToken);

CompletableFuture<ChatPostMessageResponse> result = methods.chatPostMessage(request -> request
    .channel("C012ABCDEF")
    .text("Cảnh báo từ support notification service"));
```

`CompletableFuture` có thể hoàn tất sau một khoảng chờ trong queue rồi mới đến thời gian gọi mạng. Việc nhận được future không có nghĩa request đã được gửi ngay hoặc Slack đã chấp nhận message.

## 3. `MetricsDatastore` là bộ nhớ trạng thái cho rate limit

`AsyncMethodsClient` dựa vào `MetricsDatastore` để ước lượng lưu lượng do ứng dụng tạo ra. Theo cấu hình mặc định của Java Slack SDK, datastore sử dụng bộ nhớ trong JVM (`MemoryMetricsDatastore`). `SlackConfig` mặc định bật metrics cho Web API methods.

Metrics được dùng chung giữa các Web API client trong cùng cấu hình/runtime của ứng dụng. Cả `MethodsClient` đồng bộ và `AsyncMethodsClient` đều cập nhật metrics vào datastore đó. Nhờ vậy, async client có thể tính đến lưu lượng Web API mà sync client đã tạo trong cùng JVM, dù sync client vẫn gửi request trực tiếp.

Một số dữ liệu SDK theo dõi:

| Dữ liệu | Ý nghĩa |
|---|---|
| `all_completed_calls` | Tổng số request đã hoàn tất theo method |
| `successful_calls` | Số response có `ok: true` |
| `unsuccessful_calls` | Số response có `ok: false` |
| `failed_calls` | Số lỗi truyền tải hoặc lỗi HTTP được SDK ghi nhận |
| `current_queue_size` | Số request đang chờ trong queue theo method/đích |
| `last_minute_requests` | Số request trong cửa sổ 60 giây gần nhất |
| `rateLimitedMethods` | Method/đích bị giới hạn và thời điểm được suy ra từ `Retry-After` |

Các metrics này giúp SDK và đội vận hành hiểu hoạt động trong phạm vi datastore. Chúng không phải số liệu toàn cục do Slack cung cấp và cũng không tự động bao gồm request từ JVM khác nếu datastore không được chia sẻ.

## 4. Giới hạn cốt lõi của bộ nhớ trong một JVM

Heap memory của một JVM chỉ tồn tại trong process đó. Nếu ứng dụng chạy ba pod, mặc định sẽ có ba vùng metrics độc lập:

```mermaid
flowchart TD
    A[Slack app + workspace quota] --> B[Slack platform]
    C[Pod A / JVM A] --> D[MemoryMetricsDatastore A]
    E[Pod B / JVM B] --> F[MemoryMetricsDatastore B]
    G[Pod C / JVM C] --> H[MemoryMetricsDatastore C]
    D --> C
    F --> E
    H --> G
    C --> B
    E --> B
    G --> B
```

Mỗi pod có thể biết:

- Request do chính pod đó gửi qua các client dùng datastore của nó.
- Queue mà chính JVM đó đang quản lý.
- Những phản hồi 429 mà chính JVM đó đã nhận và ghi nhận.

Mỗi pod không tự biết:

- Pod khác vừa gửi bao nhiêu request đến cùng Slack workspace.
- Queue nội bộ của các pod khác đang có bao nhiêu request.
- Một pod khác vừa nhận `Retry-After` cho cùng method và workspace.
- Tổng request thực tế của toàn bộ replica trong cùng cửa sổ rate limit.

Do đó, `AsyncMethodsClient` với datastore mặc định chỉ điều tiết tốt lưu lượng mà JVM của nó quan sát được. Khi nhiều replica cùng gửi, mỗi replica có thể dự đoán còn quota trong khi tổng lưu lượng của cả cụm đã vượt ngưỡng Slack.

## 5. Ví dụ: ba replica cùng gửi vào một workspace

Giả sử một service gửi cảnh báo qua `chat.postMessage`. Ba pod nhận các event gần như cùng lúc:

| Replica | Request trong một phút (ví dụ) | Điều mà local datastore thấy |
|---|---:|---|
| Pod A | 40 | 40 request từ A |
| Pod B | 40 | 40 request từ B |
| Pod C | 40 | 40 request từ C |
| Tổng Slack nhận | 120 | Không pod nào tự nhìn thấy tổng 120 nếu datastore độc lập |

Các con số trên chỉ minh họa, không phải quota Slack. Nếu mỗi pod tự đánh giá 40 request là an toàn, cả cụm vẫn có thể vượt giới hạn áp dụng cho app/workspace/method. Slack có thể trả HTTP 429 dù queue cục bộ của từng pod không lớn.

Một tình huống khác xảy ra khi Pod A nhận 429 và biết phải dừng method đó trong một khoảng thời gian. Nếu trạng thái rate limit chỉ nằm trong memory của A, Pod B và C có thể tiếp tục gửi cùng method đến workspace và cũng bị giới hạn. Vì thế, queue cục bộ không tương đương một bộ điều phối toàn cụm.

## 6. Vì sao nhiều client trong cùng JVM vẫn phối hợp được?

Trong cùng một process, các Web API clients được tạo từ cấu hình methods dùng chung metrics datastore có thể cùng quan sát lưu lượng. Ví dụ, một service gửi message bằng `MethodsClient`, còn service khác dùng `AsyncMethodsClient`:

```mermaid
flowchart TD
    A[SlackConfig trong JVM A] --> B[MetricsDatastore A]
    B --> C[MethodsClient]
    B --> D[AsyncMethodsClient]
    C --> E[Slack Web API]
    D --> E
```

Request sync được ghi vào metrics nhưng `MethodsClient` vẫn gửi trực tiếp, không chờ async queue. Async client có thể thấy phần traffic sync đó trong datastore cùng JVM và điều chỉnh request của mình. Cơ chế này không đồng nghĩa sync request được điều tiết; nó chỉ giúp async client ước lượng tổng tải mà process đã tạo.

Nếu một service khác trong cùng cụm chạy ở JVM B, metrics của JVM A không tự xuất hiện trong datastore của B. Việc cùng dùng bot token, cùng `Slack` app hoặc cùng database nghiệp vụ không khiến heap memory trở thành bộ nhớ dùng chung.

## 7. `MemoryMetricsDatastore(nodeCount)` giúp gì?

Java Slack SDK cho phép khai báo số node khi ứng dụng chạy trên nhiều node. Ví dụ chính thức minh họa một ứng dụng chạy trên ba node:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.MemoryMetricsDatastore;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setMetricsDatastore(new MemoryMetricsDatastore(3));

Slack slack = Slack.getInstance(config);
```

Tham số `3` thông báo cho SDK biết cùng ứng dụng đang được triển khai trên ba node. Đây là thông tin giúp cơ chế metrics trong từng node tính đến quy mô triển khai khi điều tiết lưu lượng.

Tuy nhiên, `MemoryMetricsDatastore(3)` **không biến ba vùng heap thành một datastore chung**. Mỗi JVM vẫn giữ trạng thái memory riêng. Cấu hình số node không truyền queue, request history hoặc thời điểm rate limited từ pod này sang pod khác; nó cũng không tạo một khóa phân tán để chỉ một node được gửi tại một thời điểm.

Vì vậy, đây là một hỗ trợ ước lượng cho triển khai nhiều node, không phải cơ chế phối hợp cluster-wide tương đương Redis. Nếu số replica thay đổi theo autoscaling, giá trị node count cố định có thể không còn phản ánh quy mô thực tế. Không nên xem tham số này là bảo đảm không bao giờ nhận HTTP 429.

## 8. Giới hạn khi số node thay đổi động

Một cấu hình như `MemoryMetricsDatastore(3)` phù hợp nhất khi số node tương đối ổn định và được biết trước. Với autoscaling, số pod có thể thay đổi theo tải:

- Khi scale từ ba lên sáu pod, tổng năng lực phát request của cụm có thể tăng trong khi cấu hình mỗi pod vẫn giả định ba node.
- Khi scale từ sáu xuống hai pod, cấu hình vẫn có thể tính theo sáu node và điều tiết thận trọng hơn mức cần thiết.
- Khi pod mới khởi động, bộ nhớ metrics của pod đó bắt đầu mới; pod không có lịch sử request và cooldown mà các pod cũ đã quan sát.
- Khi pod bị restart, local queue và metrics trong heap của pod đó không còn tồn tại.

Các tình huống này có thể làm tăng 429, làm giảm khả năng sử dụng quota hoặc khiến trạng thái điều tiết giữa các pod không đồng nhất. Với cụm co giãn thường xuyên, datastore dùng chung hoặc một bộ điều phối lưu lượng tập trung sẽ phù hợp hơn.

## 9. Dùng `RedisMetricsDatastore` để chia sẻ metrics giữa các node

Slack Java SDK cung cấp `RedisMetricsDatastore`. Tài liệu SDK khuyến nghị Redis cluster nếu ứng dụng cần một datastore thống nhất để thu thập metrics từ nhiều node.

Ví dụ cấu hình với Jedis:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.RedisMetricsDatastore;
import redis.clients.jedis.JedisPool;

JedisPool jedisPool = new JedisPool("redis.internal.example", 6379);

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setMetricsDatastore(
    new RedisMetricsDatastore("support-notification:production", jedisPool)
);

Slack slack = Slack.getInstance(config);
```

`support-notification:production` là namespace minh họa cho metrics của ứng dụng/môi trường. Mọi replica thuộc cùng phạm vi app và workspace cần trỏ đến datastore dùng chung với namespace tương thích. Nếu mỗi pod dùng prefix Redis khác nhau, chúng lại quan sát các tập metrics độc lập.

Khi dùng Redis:

- Các node có thể đọc/ghi metrics vào cùng datastore thay vì chỉ giữ số liệu trong heap riêng.
- Async client có thêm dữ liệu về traffic mà những node khác đã ghi nhận.
- Queue vẫn được thực thi bên trong từng process; Redis chia sẻ metrics, không biến các future và queue cục bộ thành một queue duy nhất.
- Redis trở thành một phụ thuộc vận hành mới và cần được giám sát về kết nối, độ trễ, dung lượng và khả năng sẵn sàng.

Redis metrics giúp các node có một bức tranh traffic thống nhất hơn. Nó không thay thế rate limit do Slack áp dụng và không bảo đảm tuyệt đối rằng mọi request đều được gửi đúng thời điểm nếu có client khác không dùng datastore chung.

## 10. Cấu hình Redis trong Spring Boot

Trong ứng dụng Spring, nên tạo `JedisPool`, `Slack` và `AsyncMethodsClient` dưới dạng bean dùng chung. Ví dụ:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.metrics.RedisMetricsDatastore;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import redis.clients.jedis.JedisPool;

@Configuration
public class SlackRateLimitConfiguration {

    @Bean(destroyMethod = "close")
    JedisPool slackMetricsPool(
            @Value("${slack.metrics.redis-host}") String host,
            @Value("${slack.metrics.redis-port:6379}") int port) {
        return new JedisPool(host, port);
    }

    @Bean
    Slack slack(
            JedisPool slackMetricsPool,
            @Value("${slack.metrics.namespace}") String namespace) {
        SlackConfig config = new SlackConfig();
        config.getMethodsConfig().setMetricsDatastore(
            new RedisMetricsDatastore(namespace, slackMetricsPool)
        );
        return Slack.getInstance(config);
    }

    @Bean
    AsyncMethodsClient slackAsyncMethods(
            Slack slack,
            @Value("${slack.bot-token}") String botToken) {
        return slack.methodsAsync(botToken);
    }
}
```

Cấu hình YAML có thể tham chiếu secret và Redis endpoint từ môi trường:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  metrics:
    namespace: ${SLACK_METRICS_NAMESPACE:support-notification:production}
    redis-host: ${SLACK_REDIS_HOST}
    redis-port: ${SLACK_REDIS_PORT:6379}
```

Đây là ví dụ tối thiểu. Với production, cấu hình thêm xác thực Redis, TLS, connection pool sizing, timeout và chính sách failover theo nền tảng triển khai. Mỗi replica phải dùng cùng Redis cluster và namespace cho cùng phạm vi metrics. Không dùng chung namespace giữa hai Slack app độc lập nếu chúng cần cấu hình rate limit riêng.

## 11. Phân biệt chia sẻ metrics và chia sẻ queue

Redis datastore có nhiệm vụ chia sẻ metrics; mỗi `AsyncMethodsClient` vẫn hoạt động trong process nơi nó được tạo. Điều này có nghĩa:

| Thành phần | Local memory | Redis metrics datastore |
|---|---|---|
| Metrics request đã ghi nhận | Chỉ JVM hiện tại | Có thể được các node dùng chung |
| Thông tin rate limited đã lưu | Chỉ JVM hiện tại | Có thể được chia sẻ qua datastore |
| Queue chờ gửi | Nằm trong process | Vẫn là queue cục bộ của từng client/process |
| `CompletableFuture` đang chờ | Nằm trong process | Không được chuyển sang pod khác |
| Công việc nghiệp vụ bền vững | Không được bảo đảm | Không được bảo đảm chỉ nhờ Redis metrics |
| Khôi phục job sau khi pod chết | Cần cơ chế riêng | Vẫn cần queue/outbox bền vững của ứng dụng |

Không dùng `RedisMetricsDatastore` như một message broker hoặc durable queue. Nếu pod chết khi đang giữ các future trong queue, datastore Redis không tự khôi phục các công việc đó. Với cảnh báo không được phép mất, hãy lưu delivery trong database/outbox hoặc broker bền vững rồi worker gửi qua `AsyncMethodsClient`.

## 12. Phạm vi key: executor, workspace và method

Metrics của Java Slack SDK được ghi theo executor name trong `MethodsConfig` và workspace ID. Dữ liệu được phân chia theo method; một số chỉ số queue có thể chi tiết theo method và channel, chẳng hạn `chat.postMessage_C01ABC123`.

Các điểm cần nhất quán giữa các node:

- **Executor name:** các client cần phối hợp rate limit phải dùng cùng phạm vi executor theo cấu hình SDK. Nếu chủ động tách executor name, metrics có thể bị chia thành các nhóm riêng.
- **Workspace ID:** cùng app nhưng cài ở nhiều workspace cần được theo dõi riêng theo workspace.
- **Method:** `chat.postMessage`, `conversations.history` và các method khác có thể có tier hoặc quy tắc giới hạn khác nhau.
- **Channel:** một số hành vi gửi message còn chịu giới hạn theo channel; không gộp mọi channel thành một bộ đếm tùy tiện.
- **App identity:** hai Slack app khác nhau có thể có cấu hình rate limit riêng dù cùng chạy trong một service.

Trong hầu hết trường hợp, các API clients thuộc cùng một Slack app nên dùng một metrics datastore chung. Nếu server đại diện cho nhiều Slack app độc lập, tạo `MethodsConfig`/phạm vi metrics riêng cho từng app thay vì vô tình trộn lưu lượng.

## 13. `MethodsClient` đồng bộ vẫn có thể làm tăng tải

Một giới hạn quan trọng khác là `MethodsClient` không chờ queue của `AsyncMethodsClient`. Tài liệu SDK mô tả sync client gửi request trực tiếp, trong khi cả sync và async client đều ghi metrics vào datastore.

Ví dụ trong cùng JVM:

```java
// Sync client: request được gửi trực tiếp.
var syncResponse = slack.methods(botToken).chatPostMessage(request -> request
    .channel(channelId)
    .text("Cảnh báo đồng bộ"));

// Async client: có thể được trì hoãn theo metrics và queue.
var asyncResult = slack.methodsAsync(botToken).chatPostMessage(request -> request
    .channel(channelId)
    .text("Cảnh báo bất đồng bộ"));
```

Request sync có thể tiêu thụ quota trước hoặc cùng lúc với request async. Async client có thể thấy metrics sync nếu cùng datastore, nhưng không thể quay lại và điều tiết request sync đã được gửi.

Nếu hệ thống cần điều tiết nhất quán, hãy tập trung các lệnh gửi qua một lớp sender hoặc dispatcher có chính sách chung. Tránh để một số service gọi `MethodsClient` trực tiếp trong khi những service khác dùng async queue mà không tính tổng lưu lượng.

## 14. HTTP 429 và `Retry-After`

Ngay cả khi có queue và metrics, Slack vẫn là nguồn quyết định cuối cùng về rate limit. Khi request vượt giới hạn, Slack trả HTTP `429 Too Many Requests` cùng header `Retry-After` cho biết số giây cần chờ.

Theo tài liệu Java Slack SDK, các request Web API đã được queue bởi `AsyncMethodsClient` mặc định tự retry response HTTP 429. Nếu muốn ứng dụng tự xử lý 429, bật `rejectRateLimitedCalls` trước khi tạo client:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
```

Khi bật tùy chọn này, future hoàn tất ở trạng thái exceptional khi nhận 429. Lỗi được bọc trong `MethodsCompletionException`, có thể truy xuất `SlackApiException` gốc và HTTP response để đọc `Retry-After`.

Ví dụ xử lý:

```java
import com.slack.api.methods.MethodsCompletionException;
import com.slack.api.methods.SlackApiException;

import java.util.concurrent.CompletionException;

future.whenComplete((response, failure) -> {
    if (failure == null) {
        if (response.isOk()) {
            markSent(response.getChannel(), response.getTs());
        } else {
            recordSlackError(response.getError());
        }
        return;
    }

    Throwable cause = failure instanceof CompletionException
        ? failure.getCause()
        : failure;

    if (cause instanceof MethodsCompletionException completion) {
        SlackApiException apiException = completion.getSlackApiException();
        if (apiException != null && apiException.getResponse().code() == 429) {
            String retryAfter = apiException.getResponse().header("Retry-After");
            scheduleRetry(retryAfter);
            return;
        }
    }

    recordTransportFailure(cause);
});
```

`markSent`, `recordSlackError`, `scheduleRetry` và `recordTransportFailure` là các hàm minh họa do ứng dụng định nghĩa. Không giả định mọi lỗi đều là rate limit; cần kiểm tra đúng exception và HTTP status.

## 15. Điều `rejectRateLimitedCalls` thay đổi và không thay đổi

`rejectRateLimitedCalls` chỉ thay đổi cách `methodsAsync` xử lý HTTP 429:

- Mặc định `false`: async client tự retry các response 429 theo `Retry-After`.
- Đặt `true`: future hoàn tất exceptional để ứng dụng nhận lỗi và tự lên lịch retry.
- Queueing và proactive rate limiting của async client vẫn hoạt động.
- `MethodsClient` đồng bộ không bị thay đổi thành client có queue.
- HTTP 200 với JSON `ok: false` vẫn là response API không thành công, không phải HTTP 429.
- Các HTTP error khác không tự đổi hành vi chỉ vì bật tùy chọn này.

Nếu SDK tự retry 429 mà ứng dụng cũng retry lại future hoặc delivery ở tầng worker, có thể phát sinh nhiều tầng retry. Hãy chọn rõ tầng chịu trách nhiệm và đặt giới hạn tổng thời gian cùng số lần thử.

## 16. Incoming Webhooks nằm ngoài queue của `AsyncMethodsClient`

`AsyncMethodsClient` điều tiết Slack Web API methods. Incoming Webhooks là một HTTP endpoint riêng, không được gửi qua queue của `AsyncMethodsClient` chỉ vì cùng thuộc Slack app.

Slack có thể trả HTTP 429 cho các HTTP-based API, bao gồm Incoming Webhooks. Vì vậy, nếu ứng dụng dùng webhook, cần xây dựng rate limiter hoặc queue ở tầng sender của chính ứng dụng, đọc `Retry-After` và tránh gửi lại trước thời điểm được phép.

Không giả định rằng Redis metrics của `AsyncMethodsClient` tự điều tiết webhook traffic. Nếu một service vừa gọi Web API vừa gửi webhook, hãy đưa cả hai vào một chính sách điều phối tổng thể khi chúng có thể ảnh hưởng cùng app/workspace hoặc cùng trải nghiệm channel.

## 17. Redis không tự giải quyết mọi trường hợp phân tán

Chia sẻ metrics qua Redis giúp async clients ở nhiều node có dữ liệu traffic thống nhất hơn, nhưng vẫn có các giới hạn cần quản lý:

- Các HTTP client tùy chỉnh không ghi vào `MetricsDatastore` có thể tạo lưu lượng mà SDK không quan sát.
- Incoming Webhooks không tự động đi qua queue Web API của SDK.
- `MethodsClient` đồng bộ vẫn gửi trực tiếp; metrics chung không biến nó thành async queue.
- Redis outage hoặc latency có thể ảnh hưởng khả năng đọc/ghi metrics; cần có chính sách khi datastore không sẵn sàng.
- Redis metrics không lưu trữ durable business jobs và không thay thế outbox.
- Các app/workspace khác nhau phải được phân vùng đúng; chia sẻ nhầm namespace có thể làm méo dự đoán lưu lượng.

Nếu cần bảo đảm chặt chẽ hơn về tốc độ toàn cụm, có thể đặt một dispatcher tập trung hoặc distributed token bucket ở tầng ứng dụng, phân vùng theo app/workspace/method/channel. Khi thiết kế, vẫn phải tuân thủ `Retry-After` từ Slack vì giới hạn thực tế có thể thay đổi và Slack luôn là nguồn quyết định.

## 18. Kiến trúc đề xuất cho nhiều replica

Một kiến trúc có thể kết hợp durable queue, Redis metrics và async client:

```mermaid
flowchart TD
    A[Business events] --> B[Transactional outbox / durable queue]
    B --> C[Worker pod A]
    B --> D[Worker pod B]
    B --> E[Worker pod C]
    C --> F[AsyncMethodsClient A]
    D --> G[AsyncMethodsClient B]
    E --> H[AsyncMethodsClient C]
    F --> I[RedisMetricsDatastore]
    G --> I
    H --> I
    F --> J[Slack Web API]
    G --> J
    H --> J
    J --> K[Slack app/workspace rate limit]
```

Vai trò từng thành phần:

- **Outbox hoặc durable queue:** giữ công việc cần gửi qua các lần restart và hỗ trợ retry nghiệp vụ.
- **Worker:** claim delivery, giới hạn concurrency và quản lý trạng thái gửi.
- **AsyncMethodsClient:** xếp hàng và điều tiết request trong phạm vi SDK.
- **RedisMetricsDatastore:** chia sẻ metrics giữa các replica cùng phạm vi app/workspace.
- **Slack:** áp dụng rate limit cuối cùng và trả `Retry-After` khi vượt giới hạn.

Không để queue trong JVM trở thành nơi duy nhất giữ cảnh báo quan trọng. Worker phải có thể tiếp tục xử lý delivery từ kho bền vững sau khi pod bị thay thế.

## 19. Quan sát metrics và phát hiện giới hạn local state

Nên theo dõi cả metrics SDK lẫn metrics nghiệp vụ của sender:

| Chỉ số | Cần quan sát điều gì? |
|---|---|
| `current_queue_size` | Queue có tăng liên tục hay không |
| `last_minute_requests` | Lưu lượng theo method và đích trong mỗi JVM/datastore |
| `rateLimitedMethods` | Method/đích nào vừa nhận `Retry-After` |
| `failed_calls` | Lỗi HTTP hoặc kết nối tăng bất thường |
| HTTP 429 count | Toàn cụm có đang vượt giới hạn Slack hay không |
| Queue age của delivery | Cảnh báo bị trì hoãn bao lâu trước khi gửi |
| Redis latency/errors | Metrics datastore dùng chung có đang trở thành điểm nghẽn không |
| Per-pod request rate | Các replica có phân phối lưu lượng không đồng đều không |

Không cộng các local metrics một cách mù quáng nếu chúng đã được chia sẻ qua Redis; có thể đếm trùng cùng một dữ liệu. Cần xác định nguồn đo và phạm vi mỗi metric. Dùng nhãn giới hạn như pod, workspace alias, method và outcome; tránh đưa token, webhook URL hoặc payload vào metrics.

Nếu chỉ một pod nhận nhiều 429, kiểm tra phân phối workload và executor/client configuration. Nếu tất cả pod cùng nhận 429 trong khi local queue nhỏ, đó có thể là dấu hiệu metrics không được chia sẻ hoặc có nguồn traffic khác đang dùng cùng app/workspace.

## 20. Kiểm thử giới hạn của datastore một JVM

Một bộ kiểm thử nhiều node nên mô phỏng cùng một Slack app/workspace được gọi từ nhiều process:

1. Chạy hai hoặc ba JVM với `MemoryMetricsDatastore()` mặc định; xác nhận metrics của mỗi JVM độc lập.
2. Gửi cùng method từ nhiều JVM và quan sát tổng request đến mock Slack server; xác nhận local queue không tạo một bộ đếm toàn cụm.
3. Cấu hình `MemoryMetricsDatastore(nodeCount)` theo số node đã biết; kiểm tra cách SDK điều tiết ở từng node và ghi nhận đây vẫn là memory riêng.
4. Chạy nhiều JVM với cùng Redis datastore namespace; xác nhận metrics được chia sẻ giữa các node.
5. Gửi HTTP 429 và kiểm tra `Retry-After` được tôn trọng; không gửi lại sớm.
6. Bật `rejectRateLimitedCalls` và kiểm tra future exceptional chứa `MethodsCompletionException` cùng response 429.
7. Gửi một số request bằng `MethodsClient` đồng bộ; xác nhận chúng không đi qua async queue dù metrics cùng process được cập nhật.
8. Gửi Incoming Webhook; xác nhận request không được async Web API queue tự điều tiết.
9. Restart một pod khi có công việc đang chờ; xác nhận durable queue/outbox có thể khôi phục delivery.
10. Mô phỏng Redis unavailable; xác nhận chính sách fail-safe, logging và cảnh báo vận hành hoạt động.

Kiểm thử nên dùng mock server hoặc workspace Slack thử nghiệm. Không cố tạo burst lớn trên workspace production chỉ để xác định quota. Rate limit của Slack có thể thay đổi theo method, workspace, app và chính sách áp dụng.

## 21. Chọn phương án theo mô hình triển khai

| Mô hình | Phương án phù hợp | Giới hạn cần chấp nhận |
|---|---|---|
| Một JVM, tải vừa phải | `AsyncMethodsClient` với `MemoryMetricsDatastore` mặc định | Chỉ quan sát traffic trong process |
| Nhiều node, số lượng cố định, cần ước lượng đơn giản | `MemoryMetricsDatastore(nodeCount)` | Không chia sẻ queue hoặc trạng thái thực tế giữa JVM |
| Nhiều replica cần metrics thống nhất | `RedisMetricsDatastore` dùng chung | Redis là dependency vận hành; queue vẫn local |
| Autoscaling thường xuyên hoặc nhiều nguồn gửi | Redis metrics kết hợp dispatcher/throttler tập trung | Cần thiết kế thêm partition, concurrency, retry và durable queue |
| Cảnh báo quan trọng không được mất | Durable outbox/queue + worker + AsyncMethodsClient | Không dựa vào future/queue trong heap làm nơi lưu duy nhất |

Với một service chạy nhiều replica, lựa chọn Redis metrics thường là điểm khởi đầu tốt nếu muốn các async client cùng nhìn thấy traffic đã ghi nhận. Nếu yêu cầu kiểm soát lưu lượng toàn cụm nghiêm ngặt, thêm một lớp điều phối tập trung theo app/workspace/method và xử lý mọi transport gửi Slack.

## 22. Những lỗi thường gặp

- **Nghĩ quota Slack được chia theo pod:** rate limit áp dụng theo app/workspace và method; thêm replica không tạo quota mới.
- **Dùng memory datastore mặc định trong mọi pod rồi coi đó là rate limiter toàn cụm:** mỗi JVM có trạng thái riêng.
- **Nhầm `MemoryMetricsDatastore(nodeCount)` với Redis:** khai báo số node không tạo datastore dùng chung.
- **Cho rằng async queue là durable queue:** queue trong process không bảo đảm công việc tồn tại sau restart.
- **Cho rằng `MethodsClient` cũng chờ async queue:** sync client gửi trực tiếp, dù metrics có thể được cập nhật cùng datastore trong JVM.
- **Bỏ qua traffic từ node khác:** local metrics có thể thấp trong khi tổng cụm đã vượt giới hạn.
- **Dùng namespace Redis khác nhau trên mỗi pod:** các node lại không chia sẻ cùng tập metrics.
- **Tách executor name tùy tiện:** có thể chia metrics và rate-limit configuration thành các nhóm độc lập.
- **Cho rằng Redis giải quyết cả Incoming Webhooks:** webhook cần cơ chế điều tiết riêng ở tầng ứng dụng.
- **Retry 429 ngay lập tức:** phải tuân thủ `Retry-After`.
- **Bật SDK retry và worker retry độc lập:** có thể nhân số request và kéo dài thời gian xử lý.
- **Không quan sát per-pod và toàn cụm:** khó phát hiện local state không phản ánh tổng traffic.

## 23. Nguyên tắc triển khai

`AsyncMethodsClient` là một cơ chế queue và rate-limit hỗ trợ tốt cho Slack Web API, nhưng khi dùng `MemoryMetricsDatastore` mặc định, trạng thái metrics nằm trong JVM. Trong hệ thống nhiều replica, mỗi node chỉ quan sát được phần traffic của nó; Slack vẫn tính giới hạn trên phạm vi app/workspace. Vì vậy, local queue không thể tự bảo đảm tổng lưu lượng toàn cụm luôn nằm dưới giới hạn.

`MemoryMetricsDatastore(nodeCount)` cho SDK biết quy mô triển khai đã biết, nhưng không chia sẻ state và queue giữa các process. Nếu cần metrics thống nhất, cấu hình `RedisMetricsDatastore` với cùng namespace và Redis cluster cho mọi node. Nếu cần độ bền cho công việc gửi, dùng outbox hoặc queue riêng; nếu cần điều tiết mọi nguồn gửi, thêm dispatcher/throttler ở tầng ứng dụng. Dù chọn phương án nào, luôn theo dõi HTTP 429 và tôn trọng `Retry-After` từ Slack.

## 24. Tài liệu tham khảo

- [Slack Java SDK — Using the Web API: Rate limits, MetricsDatastore, RedisMetricsDatastore](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/) — hướng dẫn chính thức về queue, metrics, số node, Redis và xử lý HTTP 429.
- [Slack API — Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/) — phạm vi giới hạn theo app/workspace/method và cách xử lý HTTP 429 cùng `Retry-After`.
- [Slack Java SDK trên GitHub](https://github.com/slackapi/java-slack-sdk) — mã nguồn và release của Java Slack SDK.
