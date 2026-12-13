# Cơ chế hàng chờ, rate limit và `MetricsDatastore` của SDK

## 1. Vì sao SDK cần hàng chờ và dữ liệu rate limit?

Ứng dụng Java/Spring có thể phát sinh nhiều thông báo trong cùng một thời điểm: nhiều worker hoàn tất tác vụ, nhiều dịch vụ phát hiện lỗi hoặc một sự kiện nghiệp vụ được gửi tới nhiều channel. Nếu mọi request Slack được gửi ngay lập tức, lưu lượng có thể vượt giới hạn của Slack, làm tăng số lỗi `429 Too Many Requests` và khiến thông báo quan trọng bị chậm.

Slack Java SDK cung cấp hai cách gọi Web API với hành vi khác nhau. `MethodsClient` gửi request đồng bộ và không tự xếp hàng để điều tiết lưu lượng. `AsyncMethodsClient` có hàng chờ nội bộ, theo dõi số request đã gửi và có thể trì hoãn request khi cần. Cả hai loại client cùng ghi nhận dữ liệu vào `MetricsDatastore`, giúp SDK ước lượng lưu lượng theo phương thức API và workspace.

Trong module `SUPPORT_NOTIFICATION_SLACK`, cơ chế này hỗ trợ gửi cảnh báo vận hành, kết quả tác vụ và cập nhật nghiệp vụ bằng Slack Web API/Slack SDK. Hàng chờ giúp kiểm soát nhịp gửi; rate limit của Slack quyết định thời điểm request được chấp nhận; `MetricsDatastore` cung cấp dữ liệu để SDK và đội vận hành hiểu tình trạng lưu lượng.

## 2. Slack áp dụng rate limit theo phạm vi nào?

Rate limit của Slack Web API chủ yếu được đánh giá theo **ứng dụng, workspace và phương thức API**. Mỗi phương thức có tier riêng; giới hạn có thể thay đổi theo thời gian và loại phương thức. Không nên giả định mọi API đều có cùng số request mỗi phút hoặc đặt một con số cố định cho toàn bộ Slack.

Ngoài giới hạn theo phương thức, một số thao tác có quy tắc riêng. Ví dụ, `chat.postMessage` thường được khuyến nghị ở mức khoảng một message mỗi giây cho mỗi channel; Slack cho phép burst ngắn nhưng có thể giới hạn nếu ứng dụng duy trì lưu lượng cao. Vì vậy, hệ thống gửi nhiều message vào một channel cần điều tiết theo channel, ngay cả khi tổng số request tới các channel khác còn thấp.

Khi vượt giới hạn, Slack trả HTTP `429 Too Many Requests` và header `Retry-After` chứa số giây cần chờ trước khi thử lại. Phản hồi này cần được tôn trọng. Việc tiếp tục gửi request trong thời gian bị giới hạn chỉ làm tăng lỗi và có thể khiến ứng dụng bị xem là gây nhiễu.

| Phạm vi | Ý nghĩa khi thiết kế |
| --- | --- |
| App + workspace + API method | Lưu lượng của một phương thức được tính trong workspace mà app đang gọi. |
| Channel với thao tác đăng message | Một channel có thể có giới hạn đăng riêng; nhiều worker cùng gửi vào một channel cần phối hợp. |
| Workspace khác | Giới hạn của một workspace không đồng nghĩa mọi workspace khác của cùng app đều bị dừng. |
| Phương thức API khác | Bị giới hạn ở một phương thức không nhất thiết chặn các phương thức khác. |

Hãy tham khảo trang rate limits của Slack và trang riêng của phương thức đang dùng để biết tier và quy tắc hiện hành. Không xây dựng thuật toán dựa trên burst tối đa chưa được Slack công bố.

## 3. Phân biệt `MethodsClient` và `AsyncMethodsClient`

Slack SDK tạo hai loại Web API client từ đối tượng `Slack`:

| Client | Cách gọi | Hành vi liên quan tới rate limit |
| --- | --- | --- |
| `MethodsClient` | `slack.methods(token)` | Gửi request đồng bộ ngay khi được gọi; không có hàng chờ chủ động để điều tiết lưu lượng. |
| `AsyncMethodsClient` | `slack.methodsAsync(token)` | Trả về `CompletableFuture`, có hàng chờ nội bộ và sử dụng metrics để trì hoãn request khi cần. |

Ví dụ khởi tạo:

```java
SlackConfig config = new SlackConfig();
Slack slack = Slack.getInstance(config);

MethodsClient syncMethods = slack.methods(botToken);
AsyncMethodsClient asyncMethods = slack.methodsAsync(botToken);
```

Hai client có thể dùng chung cấu hình và dữ liệu metrics. Nếu ứng dụng dùng `MethodsClient` cho một luồng gửi, SDK không tự xếp hàng luồng đó để tránh burst. Việc gọi đồng bộ vẫn có thể nhận HTTP 429 và ứng dụng phải xử lý lỗi theo chính sách riêng.

`AsyncMethodsClient` phù hợp khi ứng dụng có thể xử lý kết quả bất đồng bộ và muốn SDK điều tiết request Web API. Tuy nhiên, gọi bất đồng bộ không có nghĩa request luôn được gửi ngay: SDK có thể giữ request trong queue trước khi thực hiện.

## 4. Hàng chờ nội bộ của `AsyncMethodsClient`

Khi gọi một phương thức qua `AsyncMethodsClient`, SDK tạo công việc bất đồng bộ và quản lý việc gửi theo dữ liệu rate limit. Nếu lưu lượng gần chạm ngưỡng mà SDK ước lượng, request có thể được giữ lại để chờ tới thời điểm thích hợp. Điều này giúp tránh dồn nhiều request cùng lúc và giảm khả năng nhận 429.

Ví dụ:

```java
CompletableFuture<ChatPostMessageResponse> future =
    slack.methodsAsync(botToken)
        .chatPostMessage(request -> request
            .channel(channelId)
            .text("Tác vụ xuất báo cáo đã hoàn tất."));
```

Biến `future` đại diện cho kết quả cuối cùng của lời gọi. Nếu request được xếp hàng, future chưa hoàn tất cho tới khi SDK gửi request và nhận kết quả hoặc lỗi. Vì vậy, thời gian hoàn tất có thể dài hơn thời gian gọi phương thức trong mã Java.

SDK duy trì hàng chờ theo cấu trúc phù hợp với phương thức và workspace; số liệu thống kê có thể thể hiện khóa như `chat.postMessage_C01ABC123` để theo dõi lưu lượng theo channel. Hãy dùng metrics của SDK để quan sát queue và thiết kế thêm cơ chế giới hạn đầu vào nếu số lượng công việc có thể tăng nhanh hơn tốc độ Slack chấp nhận.

### Hàng chờ SDK không phải hàng đợi nghiệp vụ bền vững

Queue nội bộ của SDK điều tiết request trong tiến trình ứng dụng. Nó không thay thế một hệ thống queue bền vững hoặc Transactional Outbox. Nếu ứng dụng cần bảo đảm thông báo còn tồn tại sau khi process dừng, cần lưu sự kiện gửi vào database/queue riêng trước khi giao cho worker gọi Slack.

Một mô hình phù hợp là:

1. Service nghiệp vụ ghi sự kiện thông báo vào Outbox cùng transaction với thay đổi dữ liệu.
2. Worker đọc sự kiện và tạo request Slack.
3. Worker gọi `AsyncMethodsClient`; SDK tự điều tiết request theo metrics.
4. Worker cập nhật trạng thái delivery khi future hoàn tất.
5. Nếu ứng dụng dừng, sự kiện chưa hoàn tất vẫn còn trong Outbox để worker xử lý lại sau khi khởi động.

Nhờ vậy, queue nghiệp vụ chịu trách nhiệm lưu giữ và phân phối công việc; queue nội bộ SDK chịu trách nhiệm điều tiết request tới Slack.

## 5. Cách SDK sử dụng `MetricsDatastore`

`MetricsDatastore` lưu dữ liệu lưu lượng mà các Web API client trong SDK đã tạo ra. `AsyncMethodsClient` dùng thông tin này để ước lượng lượng request gần đây và quyết định có nên trì hoãn request tiếp theo hay không. `MethodsClient` đồng thời cập nhật metrics, nhờ đó hoạt động gửi đồng bộ cũng được tính vào dữ liệu mà async client quan sát.

Mặc định, `SlackConfig` bật một datastore lưu trong bộ nhớ JVM. Có thể khởi tạo cấu hình mặc định như sau:

```java
SlackConfig config = new SlackConfig();
Slack slack = Slack.getInstance(config);
```

Thông thường, nên dùng chung một cấu hình metrics cho các Web API client thuộc cùng Slack app để dữ liệu không bị chia nhỏ giữa các client không cần thiết. Metrics hỗ trợ nhiều workspace; dữ liệu được phân biệt theo executor name và workspace ID (`team_id`). Nếu một tiến trình vận hành nhiều Slack app độc lập, có thể tổ chức `MethodsConfig` riêng theo từng app để không trộn lẫn lưu lượng.

## 6. Những số liệu có trong `MethodsStats`

SDK ghi nhận các nhóm số liệu hữu ích cho điều tiết và chẩn đoán:

| Trường | Ý nghĩa |
| --- | --- |
| `all_completed_calls` | Tổng số request đã hoàn tất theo từng phương thức API. |
| `successful_calls` | Số response có `ok: true`. |
| `unsuccessful_calls` | Số response có `ok: false`, dù HTTP response có thể thành công. |
| `failed_calls` | Số request thất bại do exception như `SlackApiException` hoặc `IOException`. |
| `current_queue_size` | Số request đang chờ trong queue theo phương thức hoặc khóa queue tương ứng. |
| `last_minute_requests` | Số request trong 60 giây gần nhất. |
| `rateLimitedMethods` | Phương thức bị giới hạn và thời điểm epoch milliseconds mà Slack đề xuất được gọi lại theo `Retry-After`. |

Metrics được nhóm theo executor name, sau đó theo workspace ID. Ví dụ rút gọn:

```json
{
  "DEFAULT_SINGLETON_EXECUTOR": {
    "T012ABCDEF": {
      "all_completed_calls": {
        "chat.postMessage": 120,
        "users.info": 2
      },
      "successful_calls": {
        "chat.postMessage": 110
      },
      "unsuccessful_calls": {
        "chat.postMessage": 7
      },
      "failed_calls": {
        "chat.postMessage": 3
      },
      "current_queue_size": {
        "chat.postMessage_C012ABCDEF": 5
      },
      "last_minute_requests": {
        "chat.postMessage_C012ABCDEF": 100
      },
      "rateLimitedMethods": {
        "chat.postMessage_C012ABCDEF": 1780000000000
      }
    }
  }
}
```

Các số liệu trên chỉ minh họa cấu trúc. `unsuccessful_calls` và `failed_calls` biểu thị hai tình huống khác nhau: một request có thể nhận response `ok: false`, còn một request khác có thể không hoàn tất vì lỗi HTTP hoặc kết nối. Khi theo dõi chất lượng tích hợp, không gộp hai nhóm thành một chỉ số thành công/thất bại duy nhất.

## 7. Cấu hình `MemoryMetricsDatastore` khi chạy nhiều node

Mặc định, datastore dùng bộ nhớ JVM. Nếu cùng một ứng dụng được triển khai trên nhiều node, SDK cho phép khai báo số node qua `MemoryMetricsDatastore`. Ví dụ ứng dụng có ba node:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.MemoryMetricsDatastore;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setMetricsDatastore(
    new MemoryMetricsDatastore(3)
);

Slack slack = Slack.getInstance(config);
```

Tham số `3` khai báo số node đang chạy cùng ứng dụng; mặc định là `1`. Cấu hình này giúp SDK tính đến quy mô triển khai khi điều tiết. Tuy nhiên, datastore trong bộ nhớ không tự trở thành kho metrics dùng chung giữa các JVM. Mỗi node vẫn có vòng đời bộ nhớ riêng; nếu cần một nơi tổng hợp dữ liệu giữa các node, hãy cân nhắc Redis datastore.

Khi số node thay đổi do autoscaling, cần cập nhật cấu hình phù hợp với topology triển khai. Nếu khai báo sai số node, ước lượng lưu lượng của SDK có thể không phản ánh đúng quy mô thực tế.

## 8. Dùng `RedisMetricsDatastore` để chia sẻ metrics giữa các node

Nếu cần một datastore thống nhất để thu thập metrics của nhiều node, tài liệu Java Slack SDK khuyến nghị sử dụng Redis cluster. SDK cung cấp `RedisMetricsDatastore` và ví dụ tích hợp với Jedis.

Ví dụ:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.RedisMetricsDatastore;
import redis.clients.jedis.JedisPool;

JedisPool jedisPool = new JedisPool("redis-host", 6379);

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setMetricsDatastore(
    new RedisMetricsDatastore("support-notification-slack", jedisPool)
);

Slack slack = Slack.getInstance(config);
```

Chuỗi `support-notification-slack` là namespace ví dụ để phân biệt dữ liệu của ứng dụng. Trong môi trường thật, cấu hình Redis endpoint, authentication, TLS, connection pool và ACL theo chính sách hạ tầng. Không commit mật khẩu Redis hoặc token Slack vào source code.

Redis datastore giúp các node chia sẻ dữ liệu metrics để việc ước lượng lưu lượng không bị giới hạn trong một JVM. Nó là nơi lưu số liệu phục vụ SDK; nó không lưu nội dung thông báo, không thay thế Outbox và không tự bảo đảm công việc gửi được thực hiện đúng một lần.

## 9. Phạm vi chia sẻ theo executor và workspace

Metrics được ghi theo tên executor của Web API client và workspace ID. Executor mặc định là `DEFAULT_SINGLETON_EXECUTOR`. Các client dùng chung executor name sẽ dùng chung cấu hình rate-limit tương ứng. Nếu các nhóm client cần cấu hình độc lập, có thể đặt executor name riêng theo cơ chế cấu hình của phiên bản SDK đang dùng.

Ví dụ cách phân tách về mặt thiết kế:

| Nhóm client | Workspace | Executor context | Mục đích |
| --- | --- | --- | --- |
| Slack app vận hành | Workspace production | `support-ops` | Cảnh báo production và tác vụ vận hành. |
| Slack app báo cáo | Workspace báo cáo | `reporting` | Kết quả xuất và đồng bộ báo cáo. |
| Slack app staging | Workspace thử nghiệm | `support-staging` | Kiểm thử tích hợp và thông báo staging. |

Đây là tên minh họa cho cách phân vùng. Không tạo executor riêng cho từng message hoặc từng request vì sẽ làm metrics bị chia nhỏ và khiến SDK khó có cái nhìn tổng thể về lưu lượng chung. Chỉ tách khi thực sự có app hoặc rate-limit context độc lập.

## 10. Retry HTTP 429 mặc định trong `AsyncMethodsClient`

Theo mặc định, các Web API request bất đồng bộ được xếp hàng sẽ tự retry khi Slack trả HTTP 429. SDK đọc header `Retry-After`, chờ theo thời gian Slack yêu cầu và tiếp tục xử lý. Future thường chỉ hoàn tất khi nhận được response thực tế sau retry hoặc khi gặp lỗi khác.

Hành vi mặc định này thuận tiện khi ứng dụng chấp nhận việc thông báo được gửi chậm hơn một chút. Tuy nhiên, cần theo dõi queue size và độ trễ future; nếu lưu lượng đầu vào liên tục cao hơn khả năng xử lý, queue có thể tăng và thông báo tới muộn.

Tự retry HTTP 429 không đồng nghĩa SDK tự retry mọi lỗi. Các lỗi cấu hình như `invalid_auth`, `missing_scope`, `channel_not_found` hoặc response HTTP 200 có `ok: false` cần được xử lý theo nội dung lỗi. Lỗi kết nối, timeout và lỗi HTTP khác cũng cần chính sách riêng của ứng dụng.

## 11. Tự xử lý HTTP 429 bằng `rejectRateLimitedCalls`

Nếu ứng dụng cần tự quyết định cách xử lý 429, có thể bật `rejectRateLimitedCalls` trước khi tạo Slack client:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
```

Khi bật tùy chọn này, HTTP 429 làm future hoàn tất ở trạng thái exceptional completion thay vì tự chờ và retry. Exception bao ngoài có thể là `CompletionException`, bên trong là `MethodsCompletionException`, chứa `SlackApiException` gốc cùng HTTP status và header `Retry-After`.

Ví dụ đọc thông tin 429:

```java
import com.slack.api.methods.MethodsCompletionException;
import com.slack.api.methods.SlackApiException;

import java.util.concurrent.CompletionException;

future.whenComplete((response, failure) -> {
    if (failure == null) {
        if (response.isOk()) {
            markDelivered();
        } else {
            recordSlackError(response.getError());
        }
        return;
    }

    Throwable cause = failure instanceof CompletionException
        ? failure.getCause()
        : failure;

    if (cause instanceof MethodsCompletionException completionFailure) {
        SlackApiException apiFailure = completionFailure.getSlackApiException();
        if (apiFailure != null && apiFailure.getResponse().code() == 429) {
            String retryAfter = apiFailure.getResponse().header("Retry-After");
            scheduleRetry(retryAfter);
            return;
        }
    }

    recordDeliveryFailure(cause);
});
```

Các hàm `markDelivered`, `recordSlackError`, `scheduleRetry` và `recordDeliveryFailure` là logic của ứng dụng. Trong production, cần kiểm tra `retryAfter` có tồn tại và parse được, áp dụng số lần thử tối đa, backoff phù hợp và lưu trạng thái trước khi lên lịch lại.

`rejectRateLimitedCalls=true` chỉ thay đổi cách xử lý HTTP 429 của `methodsAsync`. Hàng chờ và cơ chế chủ động điều tiết vẫn hoạt động. Nó không thay đổi hành vi của `MethodsClient` đồng bộ, không tự xử lý các lỗi HTTP khác và không biến response `ok: false` thành lỗi 429. Tùy chọn này cũng không cấu hình SCIM client hoặc Audit Logs client.

## 12. Xử lý `CompletableFuture` trong ứng dụng Spring

Không nên gọi `get()` hoặc `join()` ngay sau mỗi request nếu mục tiêu là xử lý bất đồng bộ, vì thao tác đó khiến thread hiện tại chờ kết quả và làm mất lợi ích của async client. Thay vào đó, gắn callback hoặc chuyển kết quả về thành phần quản lý delivery.

Ví dụ service:

```java
@Service
public class SlackNotificationService {
    private final AsyncMethodsClient methods;
    private final DeliveryRepository deliveries;

    public SlackNotificationService(
            AsyncMethodsClient methods,
            DeliveryRepository deliveries) {
        this.methods = methods;
        this.deliveries = deliveries;
    }

    public void send(String eventId, String channelId, String text) {
        deliveries.markQueued(eventId);

        methods.chatPostMessage(request -> request
                .channel(channelId)
                .text(text))
            .whenComplete((response, failure) -> {
                if (failure != null) {
                    deliveries.markFailedOrRetryable(eventId, failure);
                } else if (response.isOk()) {
                    deliveries.markSent(eventId, response.getChannel(), response.getTs());
                } else {
                    deliveries.markRejected(eventId, response.getError());
                }
            });
    }
}
```

Đây là phác thảo về cách nối future với trạng thái delivery. Các thao tác database trong callback cần được thực hiện trong transaction phù hợp và không được ghi token hoặc nội dung nhạy cảm vào log. Nếu callback chạy trên thread do SDK quản lý, tránh thực hiện công việc blocking hoặc xử lý nặng trực tiếp trên thread đó; có thể chuyển sang executor của ứng dụng.

Nếu ứng dụng dùng `rejectRateLimitedCalls=true`, nhánh `failure` cần phân loại `MethodsCompletionException` để đọc `Retry-After`. Nếu giữ mặc định, 429 được SDK tự retry; callback có thể chỉ nhận kết quả sau khi retry kết thúc.

## 13. Phân biệt ba loại kết quả khi gọi API

Không nên gộp mọi tình huống không thành công thành “rate limit”. Có ít nhất ba nhóm:

| Nhóm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| API response hợp lệ nhưng `ok: false` | `channel_not_found`, `missing_scope`, `invalid_auth` | Sửa cấu hình, quyền hoặc dữ liệu request; không retry vô hạn. |
| HTTP 429 | Slack trả `Too Many Requests` và `Retry-After` | Để SDK tự retry theo mặc định hoặc bật reject để ứng dụng tự lên lịch lại. |
| Lỗi transport/HTTP khác | Timeout, `IOException`, HTTP 5xx | Phân loại lỗi tạm thời, retry có giới hạn và chú ý kết quả có thể chưa rõ. |

`AsyncMethodsClient` mặc định tự retry HTTP 429; điều đó không có nghĩa nó tự sửa response `ok: false`. Ví dụ, thiếu scope không được khắc phục bằng cách đợi thêm vài giây. Tương tự, timeout sau khi gửi `chat.postMessage` có thể xảy ra dù Slack đã nhận message; retry không kiểm soát có thể tạo message trùng.

## 14. Quan sát queue và rate limit bằng metrics

Metrics của SDK có thể được dùng để xây dựng dashboard và cảnh báo vận hành. Các tín hiệu nên theo dõi gồm:

- `current_queue_size`: queue đang tích tụ ở phương thức hoặc channel nào.
- `last_minute_requests`: lưu lượng trong 60 giây gần nhất.
- `rateLimitedMethods`: phương thức nào đang bị Slack yêu cầu chờ và thời điểm được thử lại.
- `successful_calls` và `unsuccessful_calls`: phân biệt response nghiệp vụ thành công/thất bại.
- `failed_calls`: số lỗi transport hoặc HTTP exception.
- Độ trễ từ lúc tạo event tới lúc future hoàn tất: cho biết thông báo bị chờ trong queue bao lâu.

Một số dấu hiệu cần điều tra:

| Dấu hiệu | Khả năng | Hành động |
| --- | --- | --- |
| Queue size tăng liên tục | Tốc độ tạo event lớn hơn tốc độ gửi được Slack chấp nhận. | Giới hạn đầu vào, gộp cảnh báo trùng, tăng worker có kiểm soát hoặc điều chỉnh lịch gửi. |
| `rateLimitedMethods` xuất hiện thường xuyên | Ứng dụng thường xuyên chạm ngưỡng. | Kiểm tra phương thức/channel có lưu lượng cao và giảm burst. |
| `unsuccessful_calls` tăng | Slack trả `ok: false` cho request. | Phân tích mã lỗi như thiếu scope hoặc channel sai. |
| `failed_calls` tăng | Lỗi kết nối, timeout hoặc HTTP không thành công. | Kiểm tra mạng, timeout, Slack API health và retry policy. |
| Future hoàn tất chậm nhưng ít 429 | Queue hoặc độ trễ mạng có thể đang tăng. | Đối chiếu queue size, thời gian xử lý và độ trễ transport. |

Không đưa token, webhook URL hoặc toàn bộ payload nhạy cảm vào metric label. Có thể dùng `eventType`, workspace ID đã được cho phép, tên phương thức và channel ID đã kiểm soát để phân tích lưu lượng.

## 15. Bật hoặc tắt thống kê

SDK bật thống kê mặc định. Nếu ứng dụng không cần dữ liệu traffic metrics, có thể tắt ở cấp `SlackConfig`:

```java
SlackConfig config = new SlackConfig();
config.setStatsEnabled(false);
```

Hoặc chỉ tắt cho Web API methods:

```java
SlackConfig config = new SlackConfig();
config.getMethodsConfig().setStatsEnabled(false);
```

Khi tắt, ứng dụng không còn các thống kê tương ứng để quan sát và `AsyncMethodsClient` mất dữ liệu traffic mà nó dùng để ước lượng lưu lượng hiện tại. Vì vậy, chỉ tắt khi đã đánh giá ảnh hưởng tới điều tiết và có hệ thống quan sát khác đáp ứng yêu cầu. Với hệ thống thông báo production, metrics thường hữu ích hơn chi phí nhỏ của việc duy trì thống kê.

## 16. Thiết kế queue nghiệp vụ để không gây nhiễu

SDK giúp điều tiết request nhưng không quyết định thông báo nào đáng gửi. Ứng dụng vẫn cần chính sách ở lớp nghiệp vụ:

- Gộp các cảnh báo lặp lại theo `eventKey` hoặc sự cố.
- Giới hạn số message cho mỗi channel trong một khoảng thời gian.
- Chỉ gửi cập nhật tiến độ ở các mốc có ý nghĩa.
- Ưu tiên cảnh báo nghiêm trọng và thông báo cần hành động.
- Đưa thông báo ít khẩn cấp vào queue riêng hoặc gom thành bản tóm tắt.
- Giữ thứ tự sự kiện liên quan khi cần, ví dụ `STARTED` phải xuất hiện trước `COMPLETED`.
- Lưu delivery state để tránh retry tạo message trùng sau timeout.

Có thể phân loại công việc theo mức ưu tiên, nhưng phải bảo đảm queue không bỏ đói các thông báo thông thường. Với `chat.postMessage`, điều tiết theo channel là cần thiết vì một channel có thể chạm giới hạn dù các channel khác còn dư khả năng gửi.

## 17. Ví dụ cấu hình cho ứng dụng nhiều node

Ví dụ sau tạo một `Slack` instance sử dụng Redis metrics datastore và cung cấp async client cho service Spring:

```java
@Configuration
public class SlackSdkConfiguration {

    @Bean
    Slack slack(JedisPool jedisPool) {
        SlackConfig config = new SlackConfig();
        config.getMethodsConfig().setMetricsDatastore(
            new RedisMetricsDatastore("support-notification-slack", jedisPool)
        );
        return Slack.getInstance(config);
    }

    @Bean
    AsyncMethodsClient slackMethods(Slack slack, SlackProperties properties) {
        return slack.methodsAsync(properties.botToken());
    }
}
```

`JedisPool` cần được cấu hình và quản lý vòng đời như một bean hạ tầng. `SlackProperties` nên nạp bot token từ secret manager hoặc biến môi trường; không hard-code token. Nếu chỉ chạy một node và không cần metrics dùng chung, có thể dùng datastore mặc định trong bộ nhớ hoặc khai báo `MemoryMetricsDatastore`.

Một `AsyncMethodsClient` có thể được inject vào các service gửi thông báo. Nếu hệ thống phục vụ nhiều Slack installation, cần chọn token và workspace đúng cho từng tenant; không dùng một token mặc định cho mọi tenant. Cấu hình executor/metrics phải phản ánh ranh giới app và workspace mà ứng dụng quản lý.

## 18. Kiểm thử queue, rate limit và metrics

Kiểm thử không nên dựa vào việc cố tình spam một workspace production. Dùng mock, HTTP stub hoặc workspace thử nghiệm để mô phỏng hành vi:

- **Queueing:** gửi nhiều request bất đồng bộ và xác minh service xử lý future khi request hoàn tất.
- **429 mặc định:** mô phỏng HTTP 429 kèm `Retry-After`, xác minh async client chờ rồi retry theo cấu hình mặc định.
- **Reject rate limited:** bật `rejectRateLimitedCalls`, xác minh future hoàn tất exceptional và ứng dụng đọc được status 429 cùng `Retry-After`.
- **API `ok: false`:** mô phỏng `missing_scope` hoặc `channel_not_found`, xác minh ứng dụng phân loại là lỗi nghiệp vụ/cấu hình chứ không phải rate limit.
- **Transport failure:** mô phỏng timeout hoặc IOException, xác minh retry có giới hạn và không tạo message trùng ngoài chính sách.
- **Metrics:** xác minh success, unsuccessful, failed, queue size và workspace context được ghi nhận theo cấu hình.
- **Nhiều node:** kiểm tra cấu hình node count hoặc Redis datastore dùng chung trong môi trường staging.
- **Backpressure:** tạo tải lớn hơn tốc độ gửi và xác minh queue nghiệp vụ có giới hạn, cảnh báo queue tăng và chính sách ưu tiên hoạt động.

Integration test chỉ nên gửi một lượng nhỏ message tới channel thử nghiệm. Không kiểm thử rate limit bằng cách cố tình vượt giới hạn trong channel production.

## 19. Checklist triển khai

- [ ] Đã chọn `MethodsClient` hay `AsyncMethodsClient` dựa trên nhu cầu đồng bộ và điều tiết.
- [ ] Đã hiểu `MethodsClient` không có queue chủ động; không giả định nó tự tránh 429.
- [ ] Đã dùng `AsyncMethodsClient` khi cần queue nội bộ và xử lý `CompletableFuture`.
- [ ] Đã chọn chính sách 429: SDK tự retry mặc định hoặc bật `rejectRateLimitedCalls` để ứng dụng tự xử lý.
- [ ] Ứng dụng phân biệt HTTP 429 với response HTTP 200 có `ok: false` và lỗi transport.
- [ ] `MetricsDatastore` được dùng chung hợp lý theo executor và workspace.
- [ ] Cấu hình node count hoặc Redis phù hợp với mô hình triển khai nhiều node.
- [ ] Metrics queue, request 60 giây, success, unsuccessful, failed và rate-limited được theo dõi.
- [ ] Queue nghiệp vụ/Outbox có độ bền và backpressure riêng; không phụ thuộc queue nội bộ SDK để lưu công việc.
- [ ] Có chính sách gộp, ưu tiên và giới hạn tần suất để tránh spam channel.
- [ ] Retry có giới hạn, tôn trọng `Retry-After` và xử lý khả năng gửi trùng sau timeout.
- [ ] Token và Redis credential được quản lý bằng secret manager, không xuất hiện trong log.

## 20. Nguyên tắc cần ghi nhớ

`AsyncMethodsClient` có hàng chờ nội bộ và sử dụng `MetricsDatastore` để ước lượng lưu lượng Web API; `MethodsClient` đồng bộ gửi request trực tiếp. Cả hai cập nhật metrics, nhưng chỉ async client có cơ chế queue và điều tiết chủ động. Theo mặc định, async client tự retry HTTP 429; bật `rejectRateLimitedCalls` nếu ứng dụng muốn nhận lỗi 429 và tự điều phối thời gian thử lại.

`MetricsDatastore` ghi nhận request theo executor và workspace, gồm số thành công, response `ok: false`, lỗi, queue size, request 60 giây và thời điểm rate limit. Bộ nhớ JVM phù hợp với cấu hình đơn giản; `MemoryMetricsDatastore(nodes)` khai báo số node; `RedisMetricsDatastore` phù hợp khi cần metrics thống nhất giữa nhiều node. Redis metrics không phải hàng đợi gửi tin bền vững. Hãy kết hợp SDK với Outbox/queue nghiệp vụ, backpressure, gộp cảnh báo và quan sát delivery để thông báo tới Slack đúng nhịp mà không gây nhiễu.

## Tài liệu tham khảo

- [Slack Java SDK — Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack API — Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
