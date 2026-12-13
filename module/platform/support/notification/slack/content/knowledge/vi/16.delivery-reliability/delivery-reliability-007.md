# Phối hợp retry của HTTP client, SDK và worker để tránh nhân số lần thử

Một lời gọi gửi Slack có thể đi qua nhiều lớp: worker lấy job từ outbox, Slack Java SDK tạo request, HTTP client truyền request, rồi proxy hoặc service mesh có thể can thiệp vào kết nối. Nếu mỗi lớp tự retry mà không biết lớp khác cũng đang retry, một sự cố nhỏ có thể tạo ra rất nhiều request. Với `chat.postMessage`, điều đó còn có thể tạo nhiều message giống nhau vì Slack không cung cấp một idempotency key chung để tự loại bỏ mọi lần gửi lặp.

Bài học này thuộc chương **Độ tin cậy khi gửi** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là phối hợp chính sách retry giữa HTTP transport, SDK, worker và hạ tầng trung gian, phân biệt lần thử logic với request HTTP thực tế và giới hạn tổng thời gian cũng như số lần gửi.

Sau bài học, bạn có thể:

- Nhận diện retry lồng nhau giữa HTTP client, Slack SDK, worker và proxy.
- Ước tính số request thực tế khi nhiều lớp cùng retry.
- Chọn một chủ sở hữu retry cho từng loại lỗi, đặc biệt là HTTP 429.
- Cấu hình AsyncMethodsClient theo chế độ SDK tự retry hoặc worker tự lên lịch lại.
- Phân biệt lỗi có thể retry an toàn với kết quả gửi chưa xác định.
- Đặt retry budget, deadline, timeout, lease và concurrency phù hợp.
- Kiểm thử để chứng minh hệ thống không nhân số lần thử hoặc tạo message trùng ngoài ý muốn.

## 1. Retry lồng nhau tạo ra vấn đề gì?

Giả sử worker gửi một cảnh báo bằng `chat.postMessage`. Worker có chính sách thử tối đa ba lần. Trong mỗi lần đó, HTTP client cũng có thể tự thử lại ba lần; SDK lại thử lại một số response rate limit. Nếu mỗi lớp độc lập quyết định retry, số request tới Slack có thể tăng theo phép nhân thay vì phép cộng.

Ví dụ đơn giản, nếu mỗi lớp thực hiện tối đa ba lần thử cho cùng một thao tác:

| Lớp | Số lần thử tối đa của lớp |
|---|---:|
| Worker | 3 |
| SDK bên trong mỗi lần worker gọi | 3 |
| HTTP client bên trong mỗi lần SDK gọi | 3 |
| Tổng request HTTP tiềm năng | 27 |

Với `A_i` là số lần gọi tối đa tại lớp thứ `i`, giới hạn lý thuyết của các lần thử lồng nhau là:

\[
N_{HTTP} \leq \prod_{i=1}^{k} A_i
\]

Đây là giới hạn minh họa khi mọi lớp đều có thể retry cùng một thao tác. Số thực tế phụ thuộc loại lỗi, điều kiện retry và việc một lớp có chuyển lỗi cho lớp trên hay không. Tuy vậy, chỉ cần hai hoặc ba lớp tự retry là số request có thể tăng nhanh.

Retry lồng nhau gây ra bốn rủi ro:

- **Tăng tải khi dịch vụ đang lỗi:** nhiều client cùng retry khiến Slack hoặc đường truyền nhận thêm request đúng lúc cần giảm tải.
- **Kéo dài thời gian xử lý:** worker có thể giữ lease trong khi SDK và HTTP client đang chờ các lần thử bên trong.
- **Tạo message trùng:** một request trước có thể đã được Slack xử lý, nhưng lớp gọi không nhận response và gửi lại.
- **Khó quan sát:** `attempt_count` của worker có thể chỉ là 1 trong khi Slack đã nhận nhiều request HTTP.

Vì vậy, không thể chỉ đặt `maxAttempts` ở worker rồi xem đó là giới hạn tổng. Cần biết rõ lớp nào retry loại lỗi nào và giới hạn của lớp đó.

## 2. Phân biệt lần thử logic và lần thử HTTP

Một **lần thử logic** là một lần worker xử lý delivery job, ví dụ lấy một outbox row và gọi service gửi Slack. Một **lần thử HTTP** là một request thực tế được truyền qua mạng. Một lần thử logic có thể tạo nhiều lần thử HTTP nếu SDK, HTTP client hoặc proxy tự retry.

Nên theo dõi hai số liệu riêng:

| Bộ đếm | Tăng khi nào | Dùng để làm gì |
|---|---|---|
| `delivery_attempt` | Worker bắt đầu một lần xử lý job bền vững | Giới hạn số lần xử lý và quyết định dead-letter |
| `http_attempt` | Một request HTTP thực sự được gửi | Đo tải, chẩn đoán retry ẩn và đối chiếu rate limit |
| `sdk_rate_limit_retry` | SDK lên lịch lại sau HTTP 429 | Quan sát retry nội bộ của SDK |
| `proxy_retry` | Proxy/service mesh phát lại request | Phát hiện retry ngoài ứng dụng |

Không cộng các bộ đếm này vào cùng một `attempt_count`. Worker không nhất thiết biết chính xác SDK hoặc proxy đã phát bao nhiêu request; dùng metrics của HTTP client, SDK và hạ tầng để bổ sung quan sát. Nếu không lấy được số lần thử HTTP, ít nhất phải ghi rõ `delivery_attempt` chỉ đếm lần worker dispatch, không phải tổng request tới Slack.

Một delivery có thể được mô tả bằng các mốc:

```text
event_id = INC-2026-0042
delivery_attempt = 2
sdk_rate_limit_retry = 1
http_attempt = 3
delivery_deadline = 2026-12-13T12:00:30Z
```

Các con số trên chỉ minh họa cách quan sát. Không đưa token, upload URL hoặc nội dung nhạy cảm vào log để giải thích retry.

## 3. Giao trách nhiệm retry cho từng lớp

Một chính sách dễ vận hành cần chỉ rõ lớp nào sở hữu retry cho từng loại lỗi. Không cần buộc một lớp duy nhất xử lý tất cả mọi trường hợp; điều quan trọng là cùng một lỗi không bị nhiều lớp độc lập phát lại.

| Lớp | Vai trò nên có | Quy tắc khuyến nghị |
|---|---|---|
| HTTP client | Truyền request và áp dụng timeout | Tắt retry tự động cho `chat.postMessage`; không phát lại POST không rõ kết quả |
| Slack Java SDK | Tạo request, quản lý queue và rate limit theo cấu hình | Chọn rõ SDK tự retry 429 hoặc trả 429 cho worker xử lý |
| Worker/outbox | Retry bền vững qua nhiều lần chạy và restart | Sở hữu lịch retry dài hạn, budget và dead-letter; chỉ retry lỗi đã phân loại an toàn |
| Proxy/service mesh | Định tuyến và bảo vệ kết nối | Tắt retry trong suốt cho Slack POST hoặc giới hạn theo chính sách đã kiểm chứng |
| Circuit breaker | Ngăn tiếp tục gọi khi phụ thuộc đang lỗi | Mở mạch để trì hoãn job, không thêm một vòng retry độc lập |

Một cấu hình điển hình cho hệ thống cảnh báo là:

- HTTP client không tự retry request gửi message.
- SDK hoặc worker được chọn làm chủ sở hữu HTTP 429, không để cả hai cùng làm.
- Worker/outbox sở hữu retry bền vững cho các lỗi tạm thời đã biết và dead-letter.
- Timeout hoặc 5xx sau khi gửi `chat.postMessage` được đưa vào `UNKNOWN` để đối soát khi không thể chứng minh request chưa tới Slack.
- Proxy/service mesh không tự retry POST tới Slack.

Nếu dùng Incoming Webhook thay cho Web API, nguyên tắc tương tự vẫn áp dụng. Webhook POST cũng có thể tạo message mới; retry sau timeout có thể đăng một message trùng.

## 4. HTTP client: kiểm soát retry ở tầng truyền tải

HTTP client chịu trách nhiệm kết nối, timeout, truyền body, nhận status và chuyển lỗi mạng. Nhiều HTTP stack có tùy chọn retry hoặc follow-up request cho một số lỗi kết nối. Một số proxy hoặc service mesh còn có chính sách retry độc lập.

Với `chat.postMessage`, không bật retry tự động chung cho mọi POST. Đây là thao tác có side effect: Slack có thể đã tạo message trước khi kết nối bị ngắt. Nếu HTTP client gửi lại mà không có cách xác minh request đầu tiên, channel có thể nhận hai message.

Thực hành nên áp dụng:

- Đặt connect timeout, write timeout và read/call timeout hữu hạn.
- Tắt automatic retry cho request POST tạo message.
- Không retry chỉ vì client không nhận được response; trước hết phân loại lỗi và xem request có thể đã được gửi hay chưa.
- Chỉ retry ở transport khi client có bằng chứng request chưa được gửi tới server, chẳng hạn lỗi phân giải DNS hoặc kết nối thất bại trước khi gửi bất kỳ byte request nào.
- Không chuyển bot token trong header `Authorization` tới host upload URL hoặc host không thuộc Slack API.
- Ghi metrics số lần request thực tế nếu HTTP stack hỗ trợ interceptor hoặc event listener.

Đối với API đọc không có side effect, chẳng hạn một số GET, retry lỗi kết nối hoặc 5xx thường an toàn hơn. Tuy vậy, vẫn cần giới hạn số lần và deadline. Không dùng cùng một retry policy cho GET đọc dữ liệu và POST tạo message.

Nếu SDK sử dụng một HTTP client được cấu hình sẵn, kiểm tra phiên bản SDK và cấu hình thực tế của HTTP transport trước khi thêm retry interceptor. Không giả định rằng một cấu hình retry của Spring `RestClient`, WebClient, OkHttp hoặc proxy có thể áp dụng giống nhau cho mọi adapter.

## 5. Slack Java SDK và HTTP 429

`AsyncMethodsClient` có hàng đợi nội bộ và cơ chế theo dõi rate limit. Theo cấu hình mặc định, async client có thể tự xếp lịch thử lại khi Slack trả HTTP 429, sử dụng header `Retry-After`. Điều này hữu ích khi muốn SDK quản lý việc điều tiết request ở tầng API.

Tùy chọn `rejectRateLimitedCalls` thay đổi hành vi này. Khi bật `rejectRateLimitedCalls=true`, lời gọi async không chờ SDK tự retry 429 theo cách mặc định; future hoàn tất bất thường để ứng dụng nhận biết rate limit và xử lý. Ứng dụng có thể đọc HTTP response và `Retry-After` qua exception do SDK bọc.

Ví dụ cấu hình để SDK sở hữu retry 429:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
// Giữ rejectRateLimitedCalls ở false (mặc định).
AsyncMethodsClient methods = Slack.getInstance(config).methodsAsync(botToken);
```

Trong chế độ này, worker gọi API và theo dõi future đến khi SDK hoàn tất hoặc lỗi. Worker không nên nhận một 429 đã được SDK xử lý nội bộ rồi lại lên lịch retry cùng request. Worker vẫn cần giới hạn tổng thời gian chờ, quản lý lease và xử lý lỗi cuối cùng nếu SDK không thể hoàn tất.

Ví dụ cấu hình để worker sở hữu retry 429:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);
AsyncMethodsClient methods = Slack.getInstance(config).methodsAsync(botToken);
```

Trong chế độ này, worker nhận lỗi rate limit, đọc `Retry-After`, lưu `next_attempt_at` và kết thúc lần xử lý hiện tại. Worker không giữ thread ngủ để chờ; nó giải phóng lease và để một lần poll sau xử lý job tới hạn. HTTP client và proxy vẫn phải tắt retry POST để không tạo thêm lớp retry.

Hai chế độ trên là hai lựa chọn điều phối. Không bật worker retry 429 trong khi vẫn để SDK tự retry cùng 429 mà không có lý do và budget được thiết kế rõ. Hành vi cụ thể có thể phụ thuộc phiên bản Slack Java SDK; hãy xác minh cấu hình của dependency đang dùng và quan sát số lần request thực tế trong môi trường thử nghiệm.

## 6. Worker/outbox là chủ sở hữu retry bền vững

Worker phù hợp để sở hữu retry dài hạn vì nó có thể lưu thời điểm thử lại vào database, tồn tại qua restart và đưa job lỗi vào dead-letter. Worker không nên giữ request thread hoặc transaction database mở chỉ để chờ retry.

Một delivery record có thể lưu:

```text
event_id: INC-2026-0042
destination_key: support-alert
status: RETRY
delivery_attempt: 2
next_attempt_at: 2026-12-13T12:00:30Z
last_error_category: RATE_LIMIT
last_http_status: 429
```

Worker claim job trong transaction ngắn, commit claim, gọi Slack ngoài transaction và cập nhật kết quả trong transaction khác. Với HTTP 429, đặt `next_attempt_at` theo `Retry-After`. Với lỗi cấu hình như `missing_scope` hoặc `not_in_channel`, dừng retry và chờ sửa quyền. Với timeout hoặc 5xx có kết quả không rõ, dùng `UNKNOWN` và đối soát trước khi phát lại.

Worker cần giới hạn:

- Số lần dispatch logic tối đa cho một delivery.
- Thời gian tồn tại tối đa của một delivery trước khi dead-letter hoặc yêu cầu vận hành.
- Số job đang xử lý đồng thời.
- Kích thước batch mỗi lần poll.
- Số request đang gửi tới cùng workspace và cùng API method.

Giới hạn worker không thay thế giới hạn SDK hoặc HTTP client. Chúng kiểm soát số công việc bền vững mà ứng dụng nhận xử lý; SDK/transport vẫn cần có cấu hình riêng để không phát sinh retry ẩn.

## 7. Phân loại lỗi trước khi quyết định retry

Không thể dùng một quy tắc “có exception thì retry” cho mọi response. Với thao tác tạo message, cần phân biệt ít nhất các nhóm sau:

| Kết quả | Có thể retry? | Hành động phù hợp |
|---|---|---|
| HTTP 429 kèm `Retry-After` | Có, sau thời gian Slack chỉ định | Một lớp được chọn sở hữu retry; lưu lịch chờ hoặc để SDK tự xử lý |
| Slack response `ok:true` và có `ts` | Không | Đánh dấu `SENT`, lưu channel và timestamp |
| HTTP 200 với `ok:false`, như `missing_scope` | Không cho tới khi sửa nguyên nhân | Đánh dấu lỗi cấu hình/quyền, không retry liên tục |
| `not_in_channel` hoặc `channel_not_found` | Không cho tới khi sửa route/membership | Giữ nguyên đích; yêu cầu quản trị viên xác minh |
| `invalid_auth` hoặc token bị thu hồi | Không cho tới khi cập nhật secret | Dừng gửi và sửa cấu hình xác thực |
| Lỗi DNS hoặc connect trước khi request được gửi | Thường có thể retry | Retry hữu hạn với backoff vì có bằng chứng request chưa tới Slack |
| Read timeout sau khi đã gửi body | Không thể kết luận an toàn | Đánh dấu `UNKNOWN`, đối soát trước khi gửi lại |
| HTTP 5xx khi gọi `chat.postMessage` | Kết quả có thể chưa xác định | Đánh dấu `UNKNOWN` nếu không chứng minh request chưa được xử lý |
| Payload sai hoặc nội dung vượt giới hạn | Không | Đưa vào lỗi dữ liệu/dead-letter, sửa payload rồi replay có kiểm soát |

Slack Web API có thể trả HTTP 200 với `ok:false`. Đây là response API hợp lệ ở tầng HTTP nhưng thất bại ở tầng nghiệp vụ. Không để retry policy của HTTP client hiểu `ok:false` như một lỗi mạng.

HTTP 429 là response rate limit với `Retry-After`. Hãy tôn trọng thời gian này. Nếu header không đọc được, dùng một khoảng chờ dự phòng bảo thủ và giới hạn số lần thử; không retry ngay lập tức.

## 8. Xây dựng retry budget và deadline

Retry budget là giới hạn tổng tài nguyên được phép tiêu thụ để hoàn tất một delivery. Nó không chỉ là số lần thử. Một job có thể chỉ được dispatch một lần nhưng SDK chờ rate limit quá lâu; ngược lại, nhiều lần thử nhanh có thể tạo tải lớn.

Nên định nghĩa rõ:

- `max_delivery_attempts`: số lần worker dispatch tối đa.
- `max_delivery_age`: thời gian tối đa từ lúc event được tạo tới lúc phải hoàn tất hoặc chuyển dead-letter.
- `max_sdk_wait`: thời gian tối đa worker chấp nhận future còn nằm trong hàng đợi SDK.
- `connect_timeout`, `write_timeout`, `read_timeout`: giới hạn thời gian ở transport.
- `lease_duration`: thời gian worker sở hữu job trước khi cần gia hạn hoặc job có thể được claim lại.
- `max_concurrency`: số lời gọi đang hoạt động đồng thời.

Ví dụ chính sách minh họa:

| Tham số | Giá trị ví dụ | Ý nghĩa |
|---|---:|---|
| `max_delivery_attempts` | 6 | Tối đa sáu lần worker dispatch |
| `max_delivery_age` | 20 phút | Sau thời hạn này chuyển sang xử lý vận hành |
| `connect_timeout` | 3 giây | Giới hạn thời gian thiết lập kết nối |
| `call_timeout` | 15 giây | Giới hạn một lần gọi transport nếu không tính thời gian queue |
| `lease_duration` | 30 giây | Worker phải hoàn tất hoặc gia hạn trước khi lease hết hạn |
| `max_concurrency` | 10 | Tối đa mười request đang được xử lý đồng thời |

Đây là số minh họa, không phải giá trị mặc định cho mọi hệ thống. Nếu SDK có thể giữ future trong queue chờ `Retry-After`, `max_sdk_wait` và `lease_duration` phải tính cả thời gian queue, không chỉ thời gian HTTP. Một worker không thể để lease hết hạn trong khi SDK vẫn còn khả năng gửi request; worker khác có thể claim cùng job và tạo message trùng.

Khi SDK tự retry 429, có hai cách quản lý lease:

1. Đặt lease đủ dài theo giới hạn chờ tối đa đã cấu hình và gia hạn lease định kỳ khi future còn pending.
2. Nếu không muốn giữ lease trong lúc SDK chờ, bật `rejectRateLimitedCalls=true` để SDK trả 429 cho worker; worker lưu `next_attempt_at`, giải phóng lease và xử lý sau.

Không đặt lease ngắn hơn timeout/queue deadline mà không có cơ chế heartbeat. Không giữ lease vô hạn khi Slack đang rate limit.

## 9. Backoff, jitter và Retry-After

Với lỗi tạm thời mà ứng dụng được phép retry, exponential backoff giúp tăng khoảng cách giữa các lần thử. Full jitter tránh nhiều worker cùng thức dậy và gửi lại đúng một thời điểm.

Ví dụ:

\[
delay_n = U(0, \min(cap, base \times 2^{n-1}))
\]

Trong đó `U(0, x)` là giá trị ngẫu nhiên phân bố đều từ 0 đến `x`. `base` là thời gian chờ ban đầu, `cap` là mức tối đa và `n` là số lần retry.

Với HTTP 429, `Retry-After` là mức chờ tối thiểu. Có thể thêm jitter dương sau thời gian Slack yêu cầu:

\[
delay_{429} = retryAfter + U(0, jitterWindow)
\]

Không áp dụng full jitter từ 0 cho 429 nếu kết quả có thể ngắn hơn `Retry-After`. Ví dụ, nếu Slack yêu cầu chờ 30 giây, worker không được thử lại sau 5 giây chỉ vì backoff của nó tính ra 5 giây.

Ví dụ hàm tính thời gian chờ cho worker:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryDelayPolicy {
    private RetryDelayPolicy() {}

    public static Duration forTransientFailure(
            int retryNumber,
            Duration base,
            Duration cap) {
        int exponent = Math.min(Math.max(retryNumber - 1, 0), 20);
        long multiplier = 1L << exponent;
        long upperBound;
        try {
            upperBound = Math.min(cap.toMillis(),
                    Math.multiplyExact(base.toMillis(), multiplier));
        } catch (ArithmeticException overflow) {
            upperBound = cap.toMillis();
        }
        long delay = ThreadLocalRandom.current().nextLong(
                Math.max(1L, upperBound + 1L));
        return Duration.ofMillis(delay);
    }

    public static Duration afterRateLimit(
            Duration retryAfter,
            Duration jitterWindow) {
        long extra = ThreadLocalRandom.current().nextLong(
                Math.max(1L, jitterWindow.toMillis() + 1L));
        return retryAfter.plusMillis(extra);
    }
}
```

Đây là ví dụ minh họa; code production cần kiểm tra giá trị âm, overflow của cấu hình và cách parse header. `Retry-After` thường biểu diễn số giây. Nếu header thiếu hoặc không hợp lệ, ghi nhận điều đó và dùng fallback bảo thủ theo chính sách đã định.

## 10. Chọn một trong hai chế độ xử lý HTTP 429

Hai chế độ sau giúp tránh worker và SDK cùng retry một response 429.

### Chế độ A: SDK quản lý 429

- Dùng `AsyncMethodsClient` với `rejectRateLimitedCalls=false`.
- SDK dùng hàng đợi và cơ chế rate limit để lên lịch lại request.
- Worker xem một lần gọi SDK là một lần dispatch logic và chờ future hoàn tất.
- Worker gia hạn lease hoặc đặt deadline đủ lớn để job không bị worker khác claim trong lúc SDK đang chờ.
- Worker không tạo retry job mới cho cùng 429 mà SDK đang tự xử lý.
- Nếu future thất bại cuối cùng hoặc quá deadline, phân loại kết quả và xử lý theo chính sách vận hành.

Chế độ này phù hợp khi muốn SDK điều tiết request và worker có thể quản lý một future đang chờ trong giới hạn thời gian.

### Chế độ B: worker quản lý 429

- Bật `rejectRateLimitedCalls=true` trên `SlackConfig` trước khi tạo client.
- SDK trả lỗi rate limit cho ứng dụng thay vì tự giữ request để retry theo mặc định.
- Worker unwrap exception, lấy HTTP status 429 và header `Retry-After`.
- Worker lưu `status=RETRY` cùng `next_attempt_at`, giải phóng lease và kết thúc lần dispatch hiện tại.
- Một poller sau đó claim job khi tới hạn.

Chế độ này phù hợp với transactional outbox cần lưu lịch retry bền vững và không muốn giữ worker lease trong thời gian chờ dài.

Không kết hợp hai chế độ cho cùng một request mà không có budget tổng rõ ràng. Nếu SDK được cấu hình tự retry 429, đừng thêm một lớp worker retry cho chính 429 đang được SDK xử lý. Nếu worker sở hữu 429, không để HTTP client hoặc proxy retry POST ở phía dưới.

## 11. Ví dụ worker lên lịch retry thay vì ngủ trong thread

Khi worker nhận được kết quả rate limit, nên lưu thời điểm retry vào database thay vì gọi `Thread.sleep`. Cách này giải phóng thread, cho phép worker xử lý job khác và giữ lịch retry qua restart.

Ví dụ pseudo-code Java:

```java
public void process(ClaimedDelivery delivery) {
    SlackSendOutcome outcome = slackGateway.send(delivery.command());

    switch (outcome.kind()) {
        case SENT -> outbox.markSent(
                delivery.id(), delivery.lockToken(),
                outcome.channelId(), outcome.messageTs());

        case RATE_LIMITED -> {
            Duration delay = retryDelayPolicy.afterRateLimit(
                    outcome.retryAfter(), Duration.ofSeconds(2));
            outbox.scheduleRetry(
                    delivery.id(), delivery.lockToken(),
                    clock.instant().plus(delay), "RATE_LIMITED");
        }

        case PERMANENT_FAILURE -> outbox.markDead(
                delivery.id(), delivery.lockToken(), outcome.errorCode());

        case UNKNOWN -> outbox.markUnknown(
                delivery.id(), delivery.lockToken(), outcome.diagnosticCode());
    }
}
```

Các kiểu `ClaimedDelivery`, `SlackSendOutcome`, `outbox` và `clock` là interface/domain model minh họa. `scheduleRetry` phải cập nhật row có điều kiện theo `lockToken`, xóa lease hiện tại và lưu `next_attempt_at` trong một transaction ngắn. Không giữ database transaction mở khi gọi Slack hoặc tính thời gian chờ.

Nếu dùng SDK tự retry 429, `slackGateway.send` chỉ trả `SENT`, lỗi cuối hoặc trạng thái chưa xác định sau khi future kết thúc; nó không phát `RATE_LIMITED` cho mỗi 429 nội bộ. Nếu worker sở hữu 429, gateway mới chuyển response 429 thành `RATE_LIMITED` và trả `Retry-After`.

## 12. Proxy, service mesh và retry ngoài ứng dụng

Retry có thể xuất hiện ngoài Java process. Service mesh, API gateway hoặc egress proxy đôi khi được cấu hình phát lại request khi upstream trả 5xx, connection reset hoặc timeout. Nếu worker đã retry, proxy lại retry thêm, số request thực tế sẽ vượt `max_delivery_attempts`.

Đối với Slack `chat.postMessage` và Incoming Webhook POST:

- Tắt automatic retry ở route/proxy nếu không thể chứng minh request chưa được gửi tới Slack.
- Không dùng policy retry chung cho mọi HTTP method; cấu hình theo host, path và method khi hạ tầng hỗ trợ.
- Nếu cần retry cho GET đọc dữ liệu, tách policy khỏi POST tạo message.
- Ghi nhận request ID hoặc trace ID ở mỗi hop nếu hệ thống hỗ trợ, nhưng không ghi token hoặc toàn bộ body.
- Kiểm tra cấu hình service mesh khi triển khai; cấu hình ở ứng dụng không tự vô hiệu hóa retry của proxy.

Không cho rằng proxy có thể xác định an toàn một request POST chưa được Slack xử lý chỉ từ việc nó không nhận được response. Connection reset sau khi gửi request có thể xảy ra sau khi Slack đã nhận và xử lý body.

## 13. Timeout, lease và trạng thái UNKNOWN

Timeout ở tầng HTTP không đồng nghĩa request chưa tới Slack. Với `chat.postMessage`, nếu client đã bắt đầu gửi body hoặc không biết request đã tới server chưa, kết quả cần được coi là chưa xác định.

Một tình huống có thể xảy ra:

1. Worker claim outbox row và bắt đầu gửi.
2. HTTP client gửi request tới Slack.
3. Slack tạo message.
4. Response bị mất hoặc tới sau khi client timeout.
5. Worker chỉ thấy timeout, không có `ts`.
6. Nếu worker retry ngay, Slack có thể tạo message thứ hai.

Khi đó:

- Đặt trạng thái `UNKNOWN`, không chuyển thẳng sang `RETRY`.
- Giữ `event_id`, destination key, thời điểm gửi và thông tin trace để đối soát.
- Kiểm tra message history hoặc metadata nếu ứng dụng có scope và quyền phù hợp.
- Nếu tìm thấy message, lưu `channel` và `ts`, chuyển `SENT`.
- Nếu xác minh chắc chắn message chưa được tạo, chuyển `RETRY` theo budget.
- Nếu không thể xác minh, chuyển cho người vận hành hoặc áp dụng chính sách nghiệp vụ đã được chấp thuận.

Lease phải được gia hạn khi request còn chạy. Nếu lease hết hạn, worker khác có thể claim cùng row trong lúc worker đầu vẫn đang chờ SDK hoặc HTTP client. Dùng heartbeat theo `lock_token` hoặc cấu hình thời gian queue/timeout nhỏ hơn lease. Khi claim token cũ không còn hợp lệ, worker cũ không được cập nhật kết quả lên row đã thuộc worker mới.

## 14. Circuit breaker và giới hạn concurrency

Retry không phải giải pháp cho mọi giai đoạn Slack không khả dụng. Nếu nhiều request liên tục gặp lỗi 5xx hoặc kết nối thất bại, circuit breaker có thể tạm dừng lời gọi mới và cho worker lên lịch xử lý lại sau. Khi mạch mở, không tạo một vòng retry nhanh bên trong circuit breaker; job nên trở về trạng thái chờ với thời gian thử tiếp được kiểm soát.

Bulkhead hoặc giới hạn concurrency giúp tránh một workspace bị lỗi chiếm hết thread và connection pool. Có thể giới hạn số lời gọi đang hoạt động theo workspace hoặc destination, đồng thời giới hạn kích thước batch outbox. Các giới hạn này cần phối hợp với hàng đợi nội bộ của `AsyncMethodsClient`.

Rate limit Slack có thể phụ thuộc API method và workspace. Không giả định một giới hạn concurrency toàn cục duy nhất phù hợp cho tất cả phương thức. Nếu nhiều loại request cùng dùng một client, theo dõi metrics theo method và điều chỉnh worker để không tạo burst vượt giới hạn.

## 15. Quan sát tổng số lần thử ở mọi lớp

Để biết retry có bị nhân lên hay không, theo dõi các chỉ số sau:

| Chỉ số | Nguồn phù hợp | Câu hỏi vận hành |
|---|---|---|
| Số lần worker dispatch | Outbox/worker | Một delivery đã được xử lý bao nhiêu lần? |
| Số HTTP request | HTTP client metrics hoặc egress telemetry | Slack thực sự nhận bao nhiêu request từ ứng dụng? |
| Số lần SDK xử lý 429 | SDK metrics/log được làm sạch | SDK đã tự trì hoãn hoặc retry bao nhiêu lần? |
| Số proxy retry | Service mesh/gateway metrics | Có lớp hạ tầng phát lại request không? |
| Tổng thời gian delivery | Outbox timestamps | Một event mất bao lâu từ lúc commit tới lúc có kết quả? |
| Tuổi của `UNKNOWN` | Outbox | Có kết quả gửi chưa xác định bị bỏ quên không? |
| Tỷ lệ message trùng | Reconciliation/audit | Có dấu hiệu retry sau timeout tạo duplicate không? |

Log nên mang `event_id`, delivery ID, destination key, worker attempt và error category. Không ghi bot token, webhook URL, payload chứa dữ liệu khách hàng hoặc upload URL. Dùng metrics label có cardinality thấp như destination, API method và error category; mã sự kiện cụ thể nằm trong log hoặc trace.

Nếu `delivery_attempt` thấp nhưng số HTTP request cao, điều tra SDK, HTTP client và proxy. Nếu thời gian xử lý dài bất thường nhưng không có nhiều request, kiểm tra SDK queue, `Retry-After`, lease heartbeat và deadline.

## 16. Kiểm thử phối hợp retry

Kiểm thử không chỉ xác minh worker có retry hay không; cần chứng minh các lớp không retry trùng trách nhiệm.

Các tình huống nên kiểm thử:

1. HTTP 200 với `ok:true`: chỉ một lần gửi logic và một kết quả `SENT`.
2. HTTP 200 với `ok:false` như `missing_scope`: không phát lại request.
3. HTTP 429 trong chế độ SDK sở hữu retry: SDK điều tiết request, worker không tạo thêm retry job cho cùng 429 nội bộ.
4. HTTP 429 trong chế độ worker sở hữu retry: SDK từ chối rate limit, worker lưu `Retry-After`, giải phóng lease và chỉ dispatch lại khi tới hạn.
5. HTTP client gặp connect failure trước khi gửi body: chỉ retry theo policy đã định và giới hạn.
6. Read timeout sau khi gửi body: chuyển `UNKNOWN`, không retry ngay.
7. HTTP 5xx từ `chat.postMessage`: thực hiện đối soát theo chính sách.
8. Proxy retry bị tắt cho Slack POST; số request HTTP không vượt budget dự kiến.
9. Worker lease hết hạn trong khi future còn pending: heartbeat hoặc timeout ngăn worker khác gửi cùng delivery.
10. Tổng thời gian vượt `max_delivery_age`: chuyển trạng thái vận hành/dead-letter, không tiếp tục retry vô hạn.
11. Retry 429 không xảy ra trước `Retry-After`.
12. `delivery_attempt` và `http_attempt` được ghi riêng, không bị cộng nhầm.

Dùng mock HTTP server để tạo response 429 có `Retry-After`, 5xx, timeout và connection reset. Dùng cấu hình thử nghiệm của Slack Java SDK để kiểm tra cả `rejectRateLimitedCalls=false` và `true`. Không tạo rate-limit storm trên workspace production để xác minh retry.

## 17. Ví dụ chính sách hoàn chỉnh cho hệ thống hỗ trợ

Một worker xử lý event `INCIDENT_UPDATED` từ transactional outbox. Khi claim job, worker tăng `delivery_attempt`, đặt lease và gọi `AsyncMethodsClient.chatPostMessage`.

Hệ thống chọn chế độ worker sở hữu HTTP 429 bằng `rejectRateLimitedCalls=true`. HTTP client và proxy không retry POST. Nếu Slack trả 429, SDK hoàn tất future bất thường; gateway unwrap `MethodsCompletionException`, đọc `SlackApiException`, lấy status 429 cùng `Retry-After`, rồi trả kết quả `RATE_LIMITED`. Worker lưu `next_attempt_at` và giải phóng lease. Không có thread nào ngủ chờ.

Nếu Slack trả HTTP 200 với `ok:false` do `not_in_channel`, worker chuyển delivery sang trạng thái chờ sửa membership. Nếu HTTP client timeout sau khi đã gửi request, worker đánh dấu `UNKNOWN`; reconciliation tìm message theo `event_id` trong conversation nếu có quyền đọc. Nếu tìm thấy, lưu `ts` và đánh dấu `SENT`; nếu không thể xác minh, chuyển cho người vận hành thay vì tự gửi lại ngay.

Worker có giới hạn sáu lần dispatch trong tối đa hai mươi phút. Các con số này được cấu hình theo mức độ ưu tiên của cảnh báo. Khi hết budget, delivery chuyển `DEAD` hoặc hàng đợi xử lý thủ công. Metrics ghi số lần worker dispatch, số request HTTP, số 429 và tuổi của trạng thái `UNKNOWN`. Nhờ mỗi lớp có một vai trò rõ ràng, retry không bị nhân lên âm thầm và người vận hành có thể giải thích tại sao một message được gửi lại.

## Tài liệu tham khảo

- [Slack Java SDK: Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Java: CompletableFuture](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html)
- [Spring Framework: HTTP clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)

## Kết luận

Retry ở HTTP client, Slack SDK, worker và proxy có thể nhân số request theo cấp số nhân nếu mỗi lớp tự phát lại cùng một thao tác. Hãy phân biệt lần thử logic với request HTTP, giao một chủ sở hữu cho từng loại lỗi và tắt retry POST ẩn ở transport/proxy. Với HTTP 429, chọn rõ SDK tự xử lý hoặc worker lưu `Retry-After` để lên lịch lại; không để cả hai cùng retry. Với timeout hoặc 5xx sau khi gửi `chat.postMessage`, dùng `UNKNOWN` và đối soát trước khi phát lại. Retry budget, deadline, lease, concurrency và metrics phải bao phủ toàn bộ đường đi để hệ thống gửi tin đáng tin cậy mà không tạo tải hoặc message trùng ngoài ý muốn.
