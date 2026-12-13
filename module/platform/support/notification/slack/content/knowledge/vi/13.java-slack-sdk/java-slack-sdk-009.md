# Cấu hình timeout, proxy và hành vi HTTP client

## 1. Vai trò của HTTP client trong Java Slack SDK

`slack-api-client` gửi request đến Slack Web API qua HTTP client. Trong ứng dụng Java/Spring, cấu hình HTTP client ảnh hưởng trực tiếp đến khả năng kết nối, độ trễ, xử lý lỗi và số lượng request có thể được gửi đồng thời.

Khi xây dựng `SUPPORT_NOTIFICATION_SLACK`, cần xác định rõ ba nhóm cấu hình:

- **Timeout:** ứng dụng chờ kết nối hoặc chờ Slack phản hồi tối đa bao lâu trước khi xem request là thất bại.
- **Proxy và TLS:** request đi qua mạng nội bộ như thế nào, proxy nào được sử dụng và chứng chỉ máy chủ được xác minh ra sao.
- **Hành vi client:** request chạy đồng bộ hay bất đồng bộ, có hàng đợi điều tiết rate limit hay không, và lỗi nào được retry.

Đây là các vấn đề liên quan nhưng không đồng nhất. Ví dụ, HTTP 429 là phản hồi rate limit từ Slack; timeout là tình trạng request không hoàn tất trong thời hạn; lỗi `missing_scope` là phản hồi nghiệp vụ cho biết token thiếu quyền. Mỗi trường hợp cần cách xử lý khác nhau.

## 2. Khởi tạo Slack client một lần khi ứng dụng bắt đầu

Java Slack SDK cung cấp facade `Slack`. Từ đối tượng này, ứng dụng tạo `MethodsClient` cho request đồng bộ hoặc `AsyncMethodsClient` cho request bất đồng bộ.

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.MethodsClient;

public class SlackClientFactory {

    public Slack createSlack(String proxyUrl) {
        SlackConfig config = new SlackConfig();

        if (proxyUrl != null && !proxyUrl.isBlank()) {
            config.setProxyUrl(proxyUrl.trim());
        }

        return Slack.getInstance(config);
    }

    public MethodsClient createMethodsClient(Slack slack, String botToken) {
        return slack.methods(botToken);
    }
}
```

Trong Spring, nên đăng ký `Slack` và client cần dùng dưới dạng bean singleton, sau đó inject vào notification service. Không tạo một Slack instance mới cho từng message. Việc tái sử dụng client giúp tránh khởi tạo liên tục các tài nguyên HTTP, giảm kết nối mới và giữ cấu hình thống nhất trong suốt vòng đời ứng dụng.

Ví dụ cấu hình ngoài mã nguồn:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  proxy-url: ${SLACK_HTTP_PROXY_URL:}
```

`SLACK_BOT_TOKEN` và `SLACK_HTTP_PROXY_URL` là biến môi trường minh họa. Token phải được cấp từ secret manager hoặc kho bí mật của môi trường chạy. Không commit token hoặc thông tin xác thực proxy vào Git.

## 3. Cấu hình proxy bằng `SlackConfig`

Trong tài liệu Java Slack SDK hiện tại, `SlackConfig` cung cấp `proxyUrl` để định tuyến các request đi ra Slack qua proxy. Giá trị cần là một URL tuyệt đối, ví dụ:

```java
SlackConfig config = new SlackConfig();
config.setProxyUrl("http://proxy.internal.example:8080");

Slack slack = Slack.getInstance(config);
```

Nếu không dùng proxy, có thể để `proxyUrl` là `null` và SDK sử dụng đường kết nối mặc định của môi trường. Hãy cấu hình proxy trước khi tạo các API client để mọi request sử dụng cùng chính sách mạng.

### Proxy trong mạng doanh nghiệp

Một proxy HTTP có thể yêu cầu ứng dụng kết nối đến proxy trước rồi tạo đường hầm HTTPS bằng CONNECT đến Slack. Trước khi triển khai, xác nhận:

- Host và port proxy có thể truy cập từ container hoặc máy chạy Spring Boot.
- Proxy cho phép kết nối HTTPS đến các endpoint Slack mà ứng dụng cần.
- DNS của proxy và các đích liên quan được phân giải đúng.
- Firewall cho phép lưu lượng đi ra cổng 443.
- Nếu có upload file, mạng cho phép truy cập các endpoint upload của Slack ngoài Web API thông thường.
- Chính sách kiểm tra TLS của proxy không làm ứng dụng từ chối chứng chỉ hợp lệ.

Nếu proxy thực hiện TLS inspection, JVM phải tin cậy CA nội bộ được tổ chức phê duyệt. Cấu hình trust store theo chính sách bảo mật của nền tảng. Không tắt hostname verification, không dùng trust manager chấp nhận mọi chứng chỉ và không bỏ qua lỗi TLS để làm cho kết nối chạy được.

### Proxy yêu cầu xác thực

Tùy chọn `proxyUrl` được tài liệu SDK công bố như một URL proxy. Nếu môi trường yêu cầu proxy authentication, hãy xác minh khả năng hỗ trợ của đúng phiên bản SDK và cơ chế xác thực do đội mạng cung cấp. Không tự nhúng username/password vào URL hoặc ghi URL có thông tin xác thực vào log. Khi cần cơ chế xác thực proxy phức tạp, có thể phải dùng transport do ứng dụng quản lý riêng.

Không giả định rằng mọi biến môi trường như `HTTP_PROXY`, `HTTPS_PROXY` hoặc `NO_PROXY` đều tự động được áp dụng giống nhau cho mọi phiên bản SDK. Hãy cấu hình `proxyUrl` rõ ràng hoặc xác minh hành vi của runtime đang triển khai.

## 4. Phân biệt các loại timeout

Timeout cần được chọn theo giai đoạn của request:

| Loại timeout | Ý nghĩa | Khi hết thời gian |
|---|---|---|
| Connect timeout | Thời gian tối đa để thiết lập kết nối đến máy chủ hoặc proxy | Không thiết lập được kết nối trong thời hạn |
| Read timeout | Thời gian chờ dữ liệu phản hồi sau khi request được gửi | Client không nhận được dữ liệu tiếp theo trong thời hạn |
| Write timeout | Thời gian tối đa để gửi request body | Client không thể gửi dữ liệu đi đủ nhanh |
| Call / request timeout | Giới hạn tổng thời gian cho toàn bộ một lần gọi, có thể bao gồm kết nối, gửi và đọc phản hồi | Toàn bộ request vượt quá deadline |

Ví dụ, connect timeout ngắn giúp phát hiện proxy hoặc đường mạng không truy cập được. Read timeout phù hợp để giới hạn thời gian chờ Slack phản hồi. Call timeout giúp bảo vệ worker khỏi bị giữ quá lâu khi nhiều giai đoạn cùng chậm.

Không đặt timeout quá ngắn chỉ để request thất bại nhanh. Khi timeout xảy ra sau khi Slack đã nhận và xử lý `chat.postMessage`, ứng dụng có thể không biết message đã được tạo hay chưa. Gửi lại ngay có thể tạo thông báo trùng. Hãy kết hợp timeout với trạng thái gửi, mã sự kiện nội bộ và quy trình đối soát.

## 5. Giới hạn cấu hình timeout của `SlackConfig`

Tài liệu cấu hình `SlackConfig` hiện tại công bố `proxyUrl` cùng một số tùy chọn như endpoint prefix, response handler và logging. Bảng tùy chọn được công bố không đưa ra các setter riêng để cấu hình connect, read hoặc write timeout.

Vì vậy, không nên tự suy đoán rồi gọi các phương thức như `setConnectTimeout(...)`, `setReadTimeout(...)` hoặc `setHttpClientTimeoutMillis(...)` nếu chúng không tồn tại trong phiên bản dependency của dự án. Hãy kiểm tra Javadoc và mã nguồn đúng phiên bản `slack-api-client` đang dùng trước khi phụ thuộc vào một API cấu hình.

Khi SDK không cung cấp mức điều khiển timeout mà hệ thống cần, có hai hướng xử lý:

1. Giữ `MethodsClient` của SDK và chấp nhận hành vi HTTP client mà phiên bản đó cung cấp, đồng thời đặt deadline ở tầng job hoặc worker để giới hạn thời gian nghiệp vụ.
2. Dùng HTTP client do ứng dụng quản lý cho các lệnh Web API cần timeout cụ thể. Khi chọn hướng này, ứng dụng phải tự serialize request, thêm Bearer token, phân tích response `ok`, xử lý `Retry-After`, phân loại lỗi và quản lý retry.

Đừng đặt một timeout cho `Future.get(...)` rồi coi đó là timeout mạng. `get(timeout)` chỉ giới hạn thời gian thread chờ kết quả; request nền có thể vẫn tiếp tục chạy. Nếu cần hủy request thật sự, hãy dùng timeout hoặc cancellation được transport hỗ trợ.

## 6. Ví dụ đặt proxy cho Slack SDK trong Spring Boot

Ví dụ sau tạo Slack instance và MethodsClient một lần khi Spring khởi động:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackSdkConfiguration {

    @Bean
    Slack slack(
            @Value("${slack.proxy-url:}") String proxyUrl) {
        SlackConfig config = new SlackConfig();

        if (proxyUrl != null && !proxyUrl.isBlank()) {
            config.setProxyUrl(proxyUrl.trim());
        }

        return Slack.getInstance(config);
    }

    @Bean
    MethodsClient slackMethods(
            Slack slack,
            @Value("${slack.bot-token}") String botToken) {
        return slack.methods(botToken);
    }
}
```

Trong cấu hình production, token và proxy URL cần được cấp từ secret manager hoặc biến môi trường được kiểm soát. Không bật log toàn bộ cấu hình bean vì có thể làm lộ thông tin nhạy cảm.

Ví dụ notification service sử dụng client:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;

    public SlackNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public void send(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack API returned: " + response.getError()
            );
        }
    }
}
```

`MethodsClient` là client đồng bộ. Lệnh gọi sẽ chặn thread cho đến khi có kết quả hoặc lỗi truyền tải. Với request trong luồng HTTP của Spring MVC, cần cân nhắc thời gian chặn và giới hạn số worker. Với ứng dụng WebFlux, không gọi client đồng bộ trực tiếp trên event-loop thread.

## 7. Dùng HTTP client do ứng dụng quản lý khi cần deadline cụ thể

Ví dụ sau minh họa Java 11+ `HttpClient`. `connectTimeout` giới hạn giai đoạn kết nối; `HttpRequest.timeout` đặt deadline cho request. Đây là cách gọi Web API trực tiếp, không sử dụng `MethodsClient` của Slack SDK.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Map;

public class SlackHttpApiClient {
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final String botToken;

    public SlackHttpApiClient(
            String botToken,
            String proxyHost,
            int proxyPort) {
        this.botToken = botToken;
        this.objectMapper = new ObjectMapper();

        HttpClient.Builder builder = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3));

        if (proxyHost != null && !proxyHost.isBlank()) {
            builder.proxy(ProxySelector.of(
                new InetSocketAddress(proxyHost, proxyPort)
            ));
        }

        this.httpClient = builder.build();
    }

    public JsonNode postMessage(String channelId, String text)
            throws IOException {
        String json = objectMapper.writeValueAsString(Map.of(
            "channel", channelId,
            "text", text
        ));

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://slack.com/api/chat.postMessage"))
            .timeout(Duration.ofSeconds(15))
            .header("Authorization", "Bearer " + botToken)
            .header("Content-Type", "application/json; charset=utf-8")
            .POST(HttpRequest.BodyPublishers.ofString(json))
            .build();

        try {
            HttpResponse<String> response = httpClient.send(
                request,
                HttpResponse.BodyHandlers.ofString()
            );

            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new IOException(
                    "Slack HTTP status: " + response.statusCode()
                );
            }

            JsonNode body = objectMapper.readTree(response.body());
            if (!body.path("ok").asBoolean(false)) {
                throw new IOException(
                    "Slack API error: " + body.path("error").asText("unknown_error")
                );
            }

            return body;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Slack request was interrupted", interrupted);
        }
    }
}
```

Đoạn mã chỉ minh họa việc cấu hình kết nối và deadline. `HttpRequest.timeout` là timeout cho toàn bộ request, không phải read timeout riêng. JDK `HttpClient` không cung cấp cùng một bộ connect/read/write/call timeout như một số thư viện HTTP khác. Nếu cần kiểm soát từng giai đoạn, hãy chọn transport có hỗ trợ các giá trị đó và quản lý phiên bản dependency rõ ràng.

Khi tự gọi Web API, phải bổ sung các phần còn thiếu cho production: phân loại HTTP 429 và đọc `Retry-After`, phân tích `ok: false`, xử lý lỗi xác thực và scope, giới hạn retry, log an toàn, lưu `channel` và `ts` khi gửi thành công. Không dùng đồng thời đoạn gọi trực tiếp này và `MethodsClient` cho cùng một sự kiện nếu không có cơ chế chống gửi trùng.

## 8. Đồng bộ và bất đồng bộ: `MethodsClient` so với `AsyncMethodsClient`

Java Slack SDK có hai kiểu client chính cho Web API:

| Client | Hành vi | Tình huống phù hợp |
|---|---|---|
| `MethodsClient` | Gọi đồng bộ; thread gọi chờ response; request được gửi trực tiếp | Tác vụ nền có số lượng request thấp hoặc luồng xử lý chấp nhận blocking |
| `AsyncMethodsClient` | Trả về `CompletableFuture`; có hàng đợi và hỗ trợ điều tiết theo metrics rate limit | Hệ thống gửi nhiều thông báo, cần tránh block thread nghiệp vụ và cần quản lý burst |

Ví dụ tạo async client:

```java
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.util.concurrent.CompletableFuture;

AsyncMethodsClient asyncMethods = slack.methodsAsync(botToken);

CompletableFuture<ChatPostMessageResponse> result =
    asyncMethods.chatPostMessage(request -> request
        .channel(channelId)
        .text("Thông báo từ worker nền"));

result.whenComplete((response, failure) -> {
    if (failure != null) {
        // Ghi nhận lỗi và cập nhật trạng thái gửi của event.
        return;
    }

    if (response.isOk()) {
        // Lưu channel và ts để theo dõi message/thread.
    } else {
        // Phân loại response.getError(); không retry mọi lỗi như nhau.
    }
});
```

Async không có nghĩa request luôn hoàn tất ngay. SDK có thể đưa request vào queue và trì hoãn để giảm nguy cơ rate limit. Vì vậy, thời gian hoàn tất của `CompletableFuture` có thể bao gồm thời gian chờ trong hàng đợi và thời gian mạng.

Không gọi `join()` hoặc `get()` ngay sau khi tạo future trong cùng một request thread nếu mục tiêu là tránh blocking. Hãy xử lý kết quả bằng callback hoặc chuyển việc gửi vào worker/background queue của ứng dụng.

## 9. Hành vi HTTP 429 và retry trong async client

Theo tài liệu Java Slack SDK, `AsyncMethodsClient` mặc định có queue và tự động retry các response HTTP 429 theo thời gian Slack yêu cầu. `MethodsClient` đồng bộ không có hàng đợi điều tiết tương tự và gửi request trực tiếp.

Nếu muốn ứng dụng tự xử lý HTTP 429 thay vì để async client retry, cấu hình trước khi tạo Slack instance:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
```

Khi bật `rejectRateLimitedCalls`, một HTTP 429 làm future hoàn tất ở trạng thái exceptional. Exception bao bọc `SlackApiException`; có thể đọc response status và header `Retry-After` để lên lịch gửi lại.

Tùy chọn này thay đổi hành vi retry 429 của `methodsAsync`. Nó không biến mọi lỗi HTTP hoặc mọi response `ok: false` thành lỗi tự retry, cũng không thay đổi hành vi của `MethodsClient` đồng bộ. Nếu không bật tùy chọn, hành vi mặc định của async client tiếp tục tự retry 429.

Khi ứng dụng chạy nhiều instance, cần tính đến việc metrics datastore mặc định nằm trong bộ nhớ JVM. Mỗi replica có thể không biết lưu lượng do replica khác tạo ra. Tài liệu SDK có hướng dẫn cấu hình số node hoặc dùng datastore chia sẻ như Redis cho các môi trường nhiều node.

## 10. Phân loại lỗi trước khi retry

Một request Web API có thể gặp ba nhóm kết quả:

| Kết quả | Cách SDK biểu diễn thường gặp | Hướng xử lý |
|---|---|---|
| HTTP 2xx và `ok: true` | Response object có `isOk() == true` | Lưu kết quả, ví dụ `channel` và `ts` |
| HTTP 2xx và `ok: false` | Response object có `isOk() == false`, kèm `error` | Sửa token, scope, channel hoặc tham số theo mã lỗi; không retry vô hạn |
| HTTP không thành công hoặc lỗi mạng | `SlackApiException` hoặc `IOException` | Kiểm tra status, response và nguyên nhân; chỉ retry lỗi tạm thời theo chính sách |

Ví dụ `missing_scope`, `invalid_auth` hoặc `channel_not_found` thường cần sửa cấu hình hoặc quyền. Retry liên tục không làm token có thêm scope hoặc làm channel xuất hiện lại.

`IOException` có thể xuất hiện khi có lỗi kết nối, hủy request hoặc timeout. Với `chat.postMessage`, timeout có thể xảy ra sau khi Slack đã xử lý request nhưng trước khi ứng dụng nhận response. Hãy lưu `event_id`, trạng thái attempt và thời điểm gửi; tránh tự động tạo message gốc mới khi kết quả lần trước chưa xác định.

Với HTTP 429, tôn trọng `Retry-After`. Với lỗi mạng tạm thời hoặc một số lỗi máy chủ, dùng backoff tăng dần, jitter và số lần thử hữu hạn. Không để retry chiếm toàn bộ worker pool hoặc tạo một vòng lặp gửi dồn dập khi Slack đang chậm.

## 11. Connection reuse và quản lý vòng đời client

Một ứng dụng gửi nhiều thông báo nên tái sử dụng Slack instance và API client đã tạo. Việc tạo client mới cho từng message có thể làm tăng số lần thiết lập TCP/TLS, tạo thêm áp lực lên proxy và giảm hiệu quả tái sử dụng kết nối.

Các nguyên tắc vận hành:

- Tạo Slack instance khi Spring context khởi động và inject vào các service cần dùng.
- Không khởi tạo lại client ở mỗi lần gọi `sendAlert`.
- Không tạo một `ExecutorService` mới cho từng notification.
- Đặt giới hạn concurrency và hàng đợi ở tầng ứng dụng để kiểm soát burst.
- Theo dõi độ trễ, queue size, số request đang chạy và tỷ lệ lỗi.
- Khi thay token hoặc proxy, cập nhật cấu hình theo quy trình triển khai; không thay đổi các biến cấu hình toàn cục tùy tiện giữa lúc request đang chạy.

HTTP connection pooling và keep-alive được quản lý bởi transport của SDK. Nếu ứng dụng cần tinh chỉnh số connection, idle timeout hoặc pool riêng, kiểm tra API công khai của đúng phiên bản SDK. Không dựa vào một lớp nội bộ hoặc reflection để sửa pool vì nâng cấp dependency có thể làm thay đổi implementation.

## 12. TLS, chứng chỉ và bảo vệ thông tin xác thực

Request đến Slack phải sử dụng HTTPS và xác minh chứng chỉ máy chủ. Trong môi trường doanh nghiệp, lỗi TLS thường xuất hiện khi proxy inspection dùng CA nội bộ chưa được JVM tin cậy.

Hãy xử lý theo thứ tự:

1. Xác định lỗi nằm ở DNS, kết nối proxy, TLS handshake hay xác minh hostname.
2. Kiểm tra chuỗi chứng chỉ được proxy hoặc Slack trả về.
3. Nếu tổ chức dùng CA nội bộ để kiểm tra TLS, thêm CA được phê duyệt vào trust store của JVM theo quy trình quản trị.
4. Khởi động lại ứng dụng và kiểm thử kết nối từ đúng container hoặc máy triển khai.
5. Xác nhận request vẫn đi đến đúng hostname Slack và chứng chỉ được xác minh.

Không dùng trust-all manager, tắt hostname verification hoặc hạ cấp TLS để vượt qua lỗi kết nối. Những cách này làm mất khả năng xác thực máy chủ và có thể khiến token bị gửi đến một endpoint giả mạo.

Không log Bearer token, header `Authorization`, proxy password, cookie hoặc URL có credential. Nếu bật log request/response, phải lọc header nhạy cảm và giới hạn nội dung được ghi.

## 13. Logging và response handler

`SlackConfig` hỗ trợ response handler để thực hiện xử lý sau khi nhận response. Tùy chọn `prettyResponseLoggingEnabled` có thể in toàn bộ JSON response ở dạng dễ đọc. Điều này hữu ích khi debug trong môi trường phát triển, nhưng không nên bật tùy tiện ở production vì response có thể chứa dữ liệu không cần ghi vào log.

Một log vận hành nên tập trung vào metadata:

| Trường log | Mục đích |
|---|---|
| `event_id` | Đối chiếu với sự kiện nghiệp vụ |
| `slack_method` | Biết API nào được gọi, ví dụ `chat.postMessage` |
| `duration_ms` | Theo dõi độ trễ tổng |
| `http_status` | Phân loại lỗi HTTP nếu có |
| `slack_error` | Mã lỗi từ response `ok: false` |
| `attempt` | Số lần thử gửi |
| `outcome` | `SUCCESS`, `API_ERROR`, `TIMEOUT`, `NETWORK_ERROR` hoặc trạng thái phù hợp |

Không ghi token, nội dung message đầy đủ, file bytes hoặc thông tin xác thực proxy. Channel ID và incident ID chỉ nên ghi ở mức cần thiết theo chính sách log của tổ chức.

## 14. Chọn timeout và concurrency theo loại thông báo

Không phải mọi loại thông báo đều cần cùng một deadline. Có thể phân nhóm như sau:

| Loại thông báo | Đặc điểm | Cách xử lý gợi ý |
|---|---|---|
| Cảnh báo production khẩn cấp | Cần gửi sớm, có thể có nhiều event cùng lúc | Gửi qua worker riêng, giới hạn concurrency, deadline hợp lý và retry có kiểm soát |
| Cập nhật tiến độ incident | Có thể gom nhiều cập nhật vào thread | Dùng queue để tránh block request nghiệp vụ; giới hạn tần suất |
| Báo cáo định kỳ hoặc file lớn | Có thể mất nhiều thời gian hơn | Chạy nền, timeout theo kích thước và thời gian upload, lưu trạng thái từng bước |
| Thông báo không quan trọng | Có thể chấp nhận trì hoãn | Đưa vào queue có giới hạn và xử lý sau khi tải giảm |

Nếu timeout quá ngắn, request có thể bị hủy trong khi Slack đã nhận dữ liệu. Nếu timeout quá dài, worker bị chiếm dụng lâu và queue tăng. Hãy đo độ trễ thực tế, xác định deadline nghiệp vụ và kiểm thử dưới tải trước khi chọn giá trị.

Một worker bị timeout không đồng nghĩa Slack chưa nhận message. Đối với thông báo tạo message mới, hãy dùng khóa sự kiện nội bộ và trạng thái `UNKNOWN` để đối soát trước khi retry. Với reply trong thread, giữ `channel_id` và `root_ts` để tránh gửi cập nhật vào sai thread.

## 15. Kiểm thử proxy và hành vi HTTP client

Kiểm thử cần chạy từ môi trường gần với production, vì proxy, DNS, trust store và firewall có thể khác máy phát triển.

| Tình huống kiểm thử | Điều cần xác nhận |
|---|---|
| Không cấu hình proxy | Ứng dụng kết nối trực tiếp theo chính sách mạng |
| Proxy hợp lệ | Request đi qua đúng proxy và đến Slack |
| Proxy không truy cập được | Ứng dụng nhận lỗi kết nối rõ ràng, không retry vô hạn |
| Proxy trả HTTP 407 | Xác định lỗi proxy authentication và chuyển cho nhóm quản trị mạng |
| Proxy TLS inspection | JVM xác minh đúng certificate chain và hostname |
| Kết nối chậm | Connect timeout hoặc request deadline được áp dụng như thiết kế |
| Slack trả HTTP 429 | Async client xử lý mặc định hoặc trả lỗi để ứng dụng tự retry theo cấu hình |
| Slack trả HTTP 200 với `ok: false` | Ứng dụng phân loại API error thay vì coi là thành công |
| Timeout sau khi gửi message | Trạng thái gửi được đánh dấu chưa xác định và không tạo message trùng ngay |
| Nhiều request đồng thời | Queue và worker pool không tăng vô hạn |

Có thể dùng HTTP mock server như MockWebServer hoặc WireMock để mô phỏng response chậm, HTTP 429, HTTP 5xx và response `ok: false`. Kiểm thử với Slack thật nên dùng workspace và channel thử nghiệm, token có scope tối thiểu và nội dung không nhạy cảm.

## 16. Ví dụ cấu hình hoàn chỉnh cho notification service

Giả sử `support-api` phát hiện nhiều incident trong thời gian ngắn. Spring khởi tạo một Slack instance có proxy, tạo async client và dùng hàng đợi nghiệp vụ để gửi thông báo. Mỗi event có `event_id`, channel đã được định tuyến và nội dung đã làm sạch.

```java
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
            String text) {
        return methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text));
    }
}
```

Slack instance được tạo ở tầng cấu hình:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;

SlackConfig config = new SlackConfig();
config.setProxyUrl("http://proxy.internal.example:8080");

Slack slack = Slack.getInstance(config);
SlackAsyncSender sender = new SlackAsyncSender(slack, botToken);
```

Luồng xử lý nghiệp vụ:

1. Nhận event và tạo `event_id` duy nhất.
2. Chọn channel ID từ cấu hình route đã được phê duyệt.
3. Ghi trạng thái `PENDING` trước khi gửi.
4. Gửi qua async client và theo dõi `CompletableFuture`.
5. Nếu `ok: true`, lưu `channel` và `ts`, sau đó đánh dấu `SENT`.
6. Nếu `ok: false`, phân loại mã lỗi và chuyển sang xử lý cấu hình hoặc quyền.
7. Nếu future thất bại do mạng hoặc timeout, đánh dấu `UNKNOWN` hoặc trạng thái tương đương để đối soát trước khi gửi lại.
8. Nếu gặp HTTP 429, dùng hành vi retry mặc định của SDK hoặc bật `rejectRateLimitedCalls` để ứng dụng tự xử lý `Retry-After`.

## 17. Những lỗi cấu hình và vận hành thường gặp

- **Tạo Slack client cho từng request:** làm tăng chi phí thiết lập kết nối và khó quản lý cấu hình; tạo client một lần khi ứng dụng khởi động.
- **Dùng setter timeout không tồn tại:** kiểm tra Javadoc đúng phiên bản; không suy đoán tên API.
- **Nhầm request timeout với connect timeout:** deadline tổng không cho biết chính xác giai đoạn nào đang chậm.
- **Coi `Future.get(timeout)` là hủy request:** thread ngừng chờ nhưng request nền có thể tiếp tục chạy.
- **Bỏ qua proxy trong production:** request có thể thất bại do egress policy dù chạy được trên máy cá nhân.
- **Nhúng mật khẩu vào proxy URL:** có nguy cơ lộ qua cấu hình, log hoặc exception.
- **Bỏ qua chứng chỉ CA nội bộ:** TLS handshake thất bại khi proxy inspection được bật.
- **Tắt xác minh TLS:** làm suy yếu bảo vệ token và dữ liệu truyền đi.
- **Dùng `MethodsClient` đồng bộ trong event loop:** có thể block toàn bộ luồng xử lý reactive.
- **Cho rằng async client không bao giờ bị rate limit:** SDK có queue và retry 429, nhưng vẫn cần kiểm soát tải và xử lý lỗi.
- **Retry mọi `IOException`:** có thể tạo message trùng nếu Slack đã nhận request trước khi kết nối bị đứt.
- **Bật pretty response logging ở production:** có thể ghi toàn bộ response không cần thiết vào log.
- **Không kiểm tra `ok`:** HTTP 2xx không đồng nghĩa thao tác Slack thành công.

## 18. Tài liệu tham khảo

- [Slack Java SDK: Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/) — khởi tạo Slack client, `SlackConfig`, proxy, async client, rate limit và xử lý lỗi.
- [Java Slack SDK `SlackConfig` Javadoc](https://javadoc.io/doc/com.slack.api/slack-api-client/latest/com/slack/api/SlackConfig.html) — đối chiếu các tùy chọn cấu hình theo phiên bản SDK.
- [Java `HttpClient` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — cấu hình kết nối, proxy và HTTP client của JDK.
- [Java `HttpRequest.Builder` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — cấu hình request timeout và request body.
