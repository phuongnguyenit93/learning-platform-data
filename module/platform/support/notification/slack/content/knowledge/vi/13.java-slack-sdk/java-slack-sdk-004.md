# AsyncMethodsClient và CompletableFuture cho lời gọi bất đồng bộ

Khi ứng dụng Java/Spring gửi nhiều thông báo Slack, gọi Web API đồng bộ có thể giữ luồng xử lý chờ mạng và dễ tạo đợt request dồn dập. Slack Java SDK cung cấp `AsyncMethodsClient`: mỗi lời gọi Web API trả về một `CompletableFuture` để ứng dụng tiếp tục công việc khác, nối các bước phụ thuộc hoặc xử lý kết quả khi request hoàn tất. Async client còn có hàng đợi và cơ chế theo dõi rate limit để điều tiết request theo giới hạn Slack.

Bài học này thuộc chương **Java Slack SDK** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là dùng `AsyncMethodsClient` cùng `CompletableFuture` để gửi thông báo không chặn luồng gọi, phối hợp các tác vụ và xử lý kết quả hoặc lỗi một cách có kiểm soát.

Sau bài học, bạn có thể:

- Phân biệt `MethodsClient` đồng bộ với `AsyncMethodsClient` bất đồng bộ.
- Khởi tạo `AsyncMethodsClient` từ `Slack.methodsAsync(token)`.
- Xử lý response bằng `thenApply`, `thenCompose`, `whenComplete` và `allOf`.
- Phân biệt response Slack có `ok: false` với lỗi làm future hoàn tất bất thường.
- Hiểu cách SDK xếp hàng request, theo dõi rate limit và mặc định retry HTTP 429.
- Chọn khi nào để SDK tự retry và khi nào ứng dụng tự xử lý `Retry-After`.
- Tích hợp lời gọi bất đồng bộ vào service Spring mà không chặn request thread hoặc nuốt lỗi.

## 1. Khi nào cần lời gọi bất đồng bộ?

`MethodsClient` thực hiện lời gọi Web API theo cách đồng bộ: phương thức chỉ trả kết quả sau khi request hoàn tất hoặc ném exception. Cách này dễ đọc và phù hợp với tác vụ ít request, quy trình đơn giản hoặc nơi luồng gọi có thể chờ kết quả.

`AsyncMethodsClient` trả về `CompletableFuture<Response>`. Phương thức gọi có thể trả future ngay, còn request được thực thi qua cơ chế bất đồng bộ của SDK. Ứng dụng có thể đăng ký callback để xử lý kết quả khi Slack phản hồi, kết hợp nhiều future hoặc trả future cho tầng gọi phía trên.

Ví dụ, hệ thống hỗ trợ nhận một batch gồm nhiều sự kiện độc lập. Nếu gửi từng message đồng bộ, một luồng xử lý có thể phải chờ lần lượt từng request. Với async client, ứng dụng tạo các future cho các request độc lập, sau đó xử lý khi chúng hoàn tất. SDK có thể xếp hàng các request và điều tiết tốc độ gửi để giảm nguy cơ vượt rate limit.

Async không có nghĩa là request chắc chắn hoàn tất nhanh hơn. Thời gian mạng, hàng đợi, rate limit và tải của Slack vẫn quyết định thời điểm có kết quả. Lợi ích chính là không bắt buộc luồng gọi phải đứng chờ và có thể phối hợp nhiều công việc đang chờ I/O.

| Tiêu chí | `MethodsClient` | `AsyncMethodsClient` |
|---|---|---|
| Kiểu trả về | Response trực tiếp | `CompletableFuture<Response>` |
| Cách nhận kết quả | Chờ phương thức trả về | Đăng ký stage/callback hoặc chờ future nếu thật sự cần |
| Điều tiết rate limit | Gửi request trực tiếp, không tự xếp hàng chủ động như async client | Có hàng đợi nội bộ và theo dõi metrics để điều tiết request |
| Phù hợp | Luồng đơn giản, ít request hoặc cần kết quả ngay | Nhiều request I/O, pipeline bất đồng bộ và xử lý batch |
| Lỗi | Response `ok:false` hoặc exception đồng bộ | Response `ok:false` hoặc future hoàn tất bất thường |

Không chuyển mọi lời gọi sang async chỉ vì có sẵn API. Nếu nghiệp vụ cần kết quả ngay để quyết định bước tiếp theo và lưu lượng thấp, client đồng bộ vẫn dễ đọc. Hãy chọn theo đặc điểm luồng xử lý và khả năng quản lý lỗi của ứng dụng.

## 2. Khởi tạo AsyncMethodsClient

Trong Slack Java SDK, `Slack` là facade để tạo các API client. `Slack.methods(token)` trả về `MethodsClient`; `Slack.methodsAsync(token)` trả về `AsyncMethodsClient`.

Ví dụ khởi tạo trực tiếp:

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;

String token = System.getenv("SLACK_BOT_TOKEN");
Slack slack = Slack.getInstance();
AsyncMethodsClient methods = slack.methodsAsync(token);
```

Với Spring, có thể đăng ký client thành bean để service dùng chung:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackAsyncConfiguration {
    @Bean
    AsyncMethodsClient slackAsyncMethods(
            @Value("${slack.bot-token}") String botToken) {
        if (botToken == null || botToken.isBlank()) {
            throw new IllegalStateException("SLACK_BOT_TOKEN is required");
        }
        return Slack.getInstance().methodsAsync(botToken);
    }
}
```

Token phải thuộc workspace mà ứng dụng cần gửi thông báo và được cấp scope cần thiết, ví dụ `chat:write` cho `chat.postMessage`. Không hard-code token trong Java hoặc file cấu hình được commit. Dùng secret manager hoặc biến môi trường để cung cấp token cho từng môi trường.

Mỗi API method có biến thể async tương ứng trong `AsyncMethodsClient`. Thay vì nhận `ChatPostMessageResponse` trực tiếp, lời gọi `chatPostMessage` trả `CompletableFuture<ChatPostMessageResponse>`.

## 3. Gửi một message và xử lý future

Ví dụ service Spring gửi một cảnh báo vào channel đã được cấu hình:

```java
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.concurrent.CompletableFuture;
import org.springframework.stereotype.Service;

@Service
public class AsyncSlackNotificationService {
    private final AsyncMethodsClient methods;

    public AsyncSlackNotificationService(AsyncMethodsClient methods) {
        this.methods = methods;
    }

    public CompletableFuture<String> send(
            String channelId,
            String message) {

        CompletableFuture<ChatPostMessageResponse> responseFuture =
                methods.chatPostMessage(req -> req
                        .channel(channelId)
                        .text(message));

        return responseFuture.thenApply(response -> {
            if (!response.isOk()) {
                throw new IllegalStateException(
                        "Slack rejected message: " + response.getError());
            }
            return response.getTs();
        });
    }
}
```

`thenApply` biến response thành một giá trị khác: ở đây là timestamp `ts` của message đã gửi. Nếu response có `ok: false`, đoạn xử lý ném exception; future kết quả sẽ hoàn tất bất thường. Nếu response có `ok: true`, future trả timestamp để tầng gọi lưu cùng `event_id` nội bộ.

Không quên kiểm tra `response.isOk()`. Slack có thể trả HTTP 200 nhưng JSON chứa `ok: false`, chẳng hạn `channel_not_found` hoặc `missing_scope`. Đây là một response bình thường ở tầng HTTP nên future có thể hoàn tất bình thường; ứng dụng phải đọc `isOk()` và `getError()` để biết nghiệp vụ gửi có thành công hay không.

## 4. Các stage thường dùng của CompletableFuture

`CompletableFuture` cho phép nối các bước xử lý mà không cần chặn luồng để chờ từng response.

| Phương thức | Dùng khi | Kết quả |
|---|---|---|
| `thenApply` | Chuyển đổi kết quả của một bước | Tạo future với kiểu kết quả mới |
| `thenAccept` | Tiêu thụ kết quả nhưng không cần trả giá trị mới | Tạo `CompletableFuture<Void>` |
| `thenRun` | Chạy hành động sau khi bước trước thành công, không cần kết quả trước | Tạo `CompletableFuture<Void>` |
| `thenCompose` | Bước tiếp theo cũng trả future và phụ thuộc kết quả bước trước | Nối hai future thành một chuỗi |
| `thenCombine` | Hai công việc độc lập cùng phải hoàn tất để tính kết quả | Kết hợp hai kết quả |
| `allOf` | Chờ một nhóm future hoàn tất | Future chung kiểu `Void` |
| `whenComplete` | Ghi nhận kết quả hoặc lỗi mà vẫn giữ nguyên kết quả gốc | Stage quan sát completion |
| `handle` | Biến cả thành công và thất bại thành một kết quả mới | Stage xử lý cả hai nhánh |
| `exceptionally` | Cung cấp giá trị thay thế khi có lỗi | Có thể phục hồi future về trạng thái thành công |

### Chuyển đổi kết quả với thenApply

Ví dụ, sau khi đăng message, lấy timestamp và tạo đối tượng tham chiếu:

```java
public record MessageReference(String channelId, String ts) {}

public CompletableFuture<MessageReference> sendAndCreateReference(
        String channelId,
        String text) {
    return methods.chatPostMessage(req -> req
                    .channel(channelId)
                    .text(text))
            .thenApply(response -> {
                if (!response.isOk()) {
                    throw new IllegalStateException(response.getError());
                }
                return new MessageReference(response.getChannel(), response.getTs());
            });
}
```

Ví dụ dùng `record` yêu cầu Java 16 trở lên. Nếu dự án đang dùng Java 8 hoặc 11, thay record bằng một class bất biến có constructor và getter. Cơ chế `CompletableFuture` vẫn dùng được trên Java 8.

### Nối các lời gọi phụ thuộc bằng thenCompose

`thenApply` phù hợp khi callback trả về một giá trị thường. Nếu callback gọi một API async khác và trả về một future, dùng `thenCompose` để tránh tạo cấu trúc `CompletableFuture<CompletableFuture<T>>`.

Ví dụ về luồng mở DM rồi gửi tin:

```java
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.Collections;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public CompletableFuture<String> sendDirectMessage(
        AsyncMethodsClient methods,
        String userId,
        String text) {

    return methods.conversationsOpen(req -> req
                    .users(Collections.singletonList(userId)))
            .thenCompose(openResponse -> {
                if (!openResponse.isOk()
                        || openResponse.getChannel() == null
                        || openResponse.getChannel().getId() == null) {
                    throw new CompletionException(new IllegalStateException(
                            "Could not open DM: " + openResponse.getError()));
                }

                String conversationId = openResponse.getChannel().getId();
                return methods.chatPostMessage(req -> req
                                .channel(conversationId)
                                .text(text))
                        .thenApply((ChatPostMessageResponse postResponse) -> {
                            if (!postResponse.isOk()) {
                                throw new CompletionException(new IllegalStateException(
                                        "Could not send DM: " + postResponse.getError()));
                            }
                            return postResponse.getTs();
                        });
            });
}
```

Luồng này cần scope phù hợp cho `conversations.open` và `chat.postMessage`, đồng thời bot phải có quyền mở DM với người nhận. `thenCompose` chỉ gọi bước gửi sau khi bước mở DM hoàn tất thành công. Nếu mở DM thất bại, future chung hoàn tất bất thường và không có request gửi tin tiếp theo.

### Quan sát kết quả bằng whenComplete

`whenComplete` hữu ích để ghi metrics hoặc log kết quả giao nhận. Nó nhận cả kết quả và lỗi:

```java
public CompletableFuture<String> sendWithObservation(
        String channelId,
        String text) {

    return methods.chatPostMessage(req -> req
                    .channel(channelId)
                    .text(text))
            .thenApply(response -> {
                if (!response.isOk()) {
                    throw new IllegalStateException(response.getError());
                }
                return response.getTs();
            })
            .whenComplete((ts, failure) -> {
                if (failure != null) {
                    // Ghi mã sự kiện và loại lỗi; không ghi token hoặc payload nhạy cảm.
                    System.err.println("Slack delivery failed: "
                            + failure.getClass().getSimpleName());
                } else {
                    System.out.println("Slack message sent: " + ts);
                }
            });
}
```

`whenComplete` không biến một future thất bại thành thành công chỉ vì callback đã chạy. Nếu bước trước thất bại, stage trả về vẫn giữ lỗi đó, trừ khi callback tự ném một lỗi khác. Không dùng callback này để đánh dấu giao nhận thành công khi `ts` không tồn tại.

### Xử lý lỗi bằng handle hoặc exceptionally

`handle` nhận cả kết quả và lỗi, phù hợp khi cần chuyển hai nhánh thành một kết quả nghiệp vụ như `SENT` hoặc `FAILED`. `exceptionally` phù hợp khi có một giá trị thay thế hợp lệ. Không dùng giá trị mặc định giả như `"sent"` để che lỗi gửi Slack.

Ví dụ tạo kết quả giao nhận:

```java
public CompletableFuture<DeliveryResult> sendResult(
        String channelId,
        String text) {

    return methods.chatPostMessage(req -> req
                    .channel(channelId)
                    .text(text))
            .handle((response, failure) -> {
                if (failure != null) {
                    return DeliveryResult.failed(failure.getClass().getSimpleName());
                }
                if (!response.isOk()) {
                    return DeliveryResult.failed(response.getError());
                }
                return DeliveryResult.sent(response.getTs());
            });
}

public final class DeliveryResult {
    private final boolean sent;
    private final String reference;
    private final String error;

    private DeliveryResult(boolean sent, String reference, String error) {
        this.sent = sent;
        this.reference = reference;
        this.error = error;
    }

    public static DeliveryResult sent(String ts) {
        return new DeliveryResult(true, ts, null);
    }

    public static DeliveryResult failed(String error) {
        return new DeliveryResult(false, null, error);
    }

    public boolean isSent() { return sent; }
    public String getReference() { return reference; }
    public String getError() { return error; }
}
```

Ví dụ này chuyển lỗi thành kết quả `FAILED` để tầng nghiệp vụ có thể lưu trạng thái. Nếu hệ thống cần retry hoặc chuyển job sang dead-letter queue, hãy giữ thông tin nguyên nhân và trạng thái đủ chi tiết; đừng biến mọi lỗi thành một chuỗi thông báo chung khiến việc vận hành không thể phân loại.

## 5. Chờ nhiều lời gọi độc lập với allOf

Nếu nhiều thông báo độc lập cần được gửi, có thể tạo một future cho mỗi message và dùng `CompletableFuture.allOf` để biết khi toàn bộ batch hoàn tất.

```java
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.concurrent.CompletableFuture;
import java.util.List;
import java.util.concurrent.CompletionException;

public CompletableFuture<Void> sendBatch(List<String> channelIds) {
    List<CompletableFuture<ChatPostMessageResponse>> sends = channelIds.stream()
            .map(channelId -> methods.chatPostMessage(req -> req
                    .channel(channelId)
                    .text("Có cập nhật vận hành mới.")))
            .toList();

    CompletableFuture<Void> all = CompletableFuture.allOf(
            sends.toArray(new CompletableFuture<?>[0]));

    return all.thenRun(() -> {
        for (CompletableFuture<ChatPostMessageResponse> send : sends) {
            ChatPostMessageResponse response = send.join();
            if (!response.isOk()) {
                throw new CompletionException(new IllegalStateException(
                        "Slack rejected one message: " + response.getError()));
            }
        }
    });
}
```

`allOf` trả về `CompletableFuture<Void>`, không tự gom response thành danh sách. Sau khi `allOf` hoàn tất thành công, các future thành phần đã hoàn tất nên `join()` trong callback không phải chờ mạng thêm. Nếu một future hoàn tất bất thường, `allOf` cũng thất bại và `thenRun` không chạy; cần xử lý lỗi ở stage tiếp theo hoặc quan sát từng future nếu cần báo cáo kết quả từng đích.

Ví dụ dùng `Stream.toList()` cần Java 16 trở lên. Với Java 8 hoặc 11, thay bằng `.collect(Collectors.toList())`. Không tạo một batch vô hạn trong bộ nhớ; giới hạn số job đang hoạt động, chia batch hoặc đưa sự kiện vào hàng đợi có kiểm soát. Async client có hàng đợi rate limit nhưng không thay thế durable queue của ứng dụng.

## 6. Phân biệt response lỗi và future lỗi

Đây là điểm quan trọng nhất khi xử lý async Slack API. Có hai nhóm lỗi khác nhau:

| Tình huống | Trạng thái future | Cách xử lý |
|---|---|---|
| Slack trả HTTP 200 với `ok: true` | Hoàn tất bình thường với response thành công | Lấy dữ liệu như `ts` hoặc `channel` |
| Slack trả HTTP 200 với `ok: false` | Hoàn tất bình thường với response lỗi nghiệp vụ | Kiểm tra `isOk()` và `getError()` rồi chuyển thành trạng thái lỗi phù hợp |
| Slack trả HTTP không thành công, ví dụ 5xx hoặc 429 khi cấu hình từ chối retry tự động | Hoàn tất bất thường | Xử lý exception trong future chain hoặc callback |
| Lỗi kết nối, timeout hoặc request bị hủy | Hoàn tất bất thường | Xem cause, phân loại lỗi mạng và quyết định retry có kiểm soát |

Trong SDK, lỗi HTTP hoặc lỗi kết nối có thể được bọc trong `CompletionException` khi đi qua stage. Không chỉ kiểm tra kiểu exception ở lớp ngoài cùng; cần mở cause để xem nguyên nhân thực tế.

Ví dụ hàm gỡ lớp bọc:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

public static Throwable unwrapCompletionFailure(Throwable failure) {
    Throwable current = failure;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

Không nhầm `CompletionException` với lỗi Slack cụ thể. Nó thường chỉ là lớp bọc cho lỗi phát sinh trong stage hoặc request async; hãy kiểm tra cause trước khi quyết định xử lý.

## 7. Rate limit và hàng đợi nội bộ của AsyncMethodsClient

Slack giới hạn tốc độ Web API theo ứng dụng và workspace. `AsyncMethodsClient` có hàng đợi nội bộ và sử dụng metrics để ước lượng lưu lượng đã gửi, từ đó có thể trì hoãn request nhằm tránh tạo burst vượt giới hạn. `MethodsClient` đồng bộ gửi request trực tiếp và không có cơ chế xếp hàng chủ động tương tự.

SDK duy trì metrics trong `MetricsDatastore`. Mặc định, `SlackConfig` dùng datastore trong bộ nhớ JVM. Sync client và async client có thể dùng chung dữ liệu metrics để SDK hiểu lưu lượng đã phát sinh. Các số liệu có thể theo dõi gồm:

- Tổng số request theo API method.
- Số response thành công (`ok: true`).
- Số response nghiệp vụ không thành công (`ok: false`).
- Số request thất bại do exception hoặc lỗi kết nối.
- Kích thước hàng đợi hiện tại.
- Số request trong 60 giây gần nhất.
- Phương thức đang bị rate limit và thời điểm có thể thử lại theo phản hồi Slack.

Không nên xem hàng đợi SDK như một hàng đợi công việc bền vững. Nó nằm trong tiến trình ứng dụng; nếu JVM dừng, các future và request chưa xử lý có thể không còn. Với cảnh báo không được phép mất, lưu sự kiện vào outbox hoặc message broker trước, rồi worker lấy job và gọi async client. Lưu kết quả giao nhận vào kho dữ liệu để có thể khôi phục sau restart.

### Mặc định SDK tự retry HTTP 429

Theo cấu hình mặc định, các Web API call được xếp hàng bởi async client tự retry khi nhận HTTP 429. SDK đọc `Retry-After` và lên lịch gửi lại theo cơ chế rate limit. Ứng dụng không nên bọc mọi lời gọi trong một vòng retry riêng không phân biệt nguyên nhân; làm vậy có thể nhân đôi retry, tạo burst hoặc gửi trùng.

HTTP 200 với `ok: false` không phải HTTP 429. Cơ chế retry rate limit không biến lỗi `channel_not_found`, `missing_scope` hoặc `not_in_channel` thành thành công. Những lỗi này cần sửa cấu hình hoặc quyền.

### Chủ động xử lý HTTP 429

Nếu ứng dụng cần tự điều khiển phản hồi 429, bật `rejectRateLimitedCalls` trước khi tạo Slack client:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
AsyncMethodsClient methods = slack.methodsAsync(token);
```

Khi bật tùy chọn này, HTTP 429 làm future hoàn tất bất thường thay vì được SDK tự retry. Callback có thể nhận `CompletionException`, cause là `MethodsCompletionException`, lớp này bọc `SlackApiException` chứa HTTP response và header `Retry-After`.

Ví dụ phân loại lỗi 429:

```java
import com.slack.api.methods.MethodsCompletionException;
import com.slack.api.methods.SlackApiException;
import java.util.concurrent.CompletionException;

methods.usersList(req -> req).whenComplete((response, failure) -> {
    if (failure == null) {
        if (!response.isOk()) {
            // HTTP response hợp lệ nhưng Slack báo lỗi nghiệp vụ.
            System.err.println("Slack API error: " + response.getError());
        }
        return;
    }

    Throwable cause = unwrapCompletionFailure(failure);
    if (cause instanceof MethodsCompletionException) {
        SlackApiException apiException =
                ((MethodsCompletionException) cause).getSlackApiException();

        if (apiException != null
                && apiException.getResponse() != null
                && apiException.getResponse().code() == 429) {
            String retryAfterSeconds =
                    apiException.getResponse().header("Retry-After");
            // Lên lịch retry sau khoảng thời gian Slack yêu cầu.
            System.err.println("Rate limited; retry after " + retryAfterSeconds);
        }
    }
});
```

`rejectRateLimitedCalls=true` chỉ thay đổi cách xử lý HTTP 429 của `methodsAsync`. Hàng đợi và cơ chế điều tiết chủ động vẫn hoạt động. Các response HTTP 200 có `ok:false`, lỗi HTTP khác, và lời gọi `MethodsClient` đồng bộ vẫn theo cách xử lý riêng. Khi tự retry, parse `Retry-After`, áp dụng số lần thử hữu hạn và lưu trạng thái job; không dùng một khoảng chờ cố định thay cho giá trị Slack trả về.

## 8. Cấu hình metrics khi chạy nhiều instance

Datastore mặc định nằm trong bộ nhớ của một JVM. Nếu ứng dụng chạy nhiều replica, mỗi instance có thể nhìn thấy một phần lưu lượng nếu không cấu hình cách chia sẻ metrics phù hợp. SDK hỗ trợ cấu hình số node cho `MemoryMetricsDatastore`; với nhiều node cần một góc nhìn chung về lưu lượng, tài liệu SDK khuyến nghị datastore dùng chung như Redis.

Ví dụ chỉ định ứng dụng chạy trên ba node:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.MemoryMetricsDatastore;

SlackConfig config = new SlackConfig();
config.getMethodsConfig()
        .setMetricsDatastore(new MemoryMetricsDatastore(3));

Slack slack = Slack.getInstance(config);
```

Khi cần chia sẻ metrics thực sự giữa các replica, có thể cấu hình `RedisMetricsDatastore` với Redis client được quản lý trong ứng dụng. Redis cần được vận hành có tính sẵn sàng, bảo mật và namespace phù hợp. Không tạo datastore riêng cho từng request; cấu hình client và datastore nên được khởi tạo một lần ở startup rồi tái sử dụng.

Các client dùng chung executor name cũng dùng chung cấu hình rate limit tương ứng. Nếu hai Slack app hoặc hai nhóm client cần cấu hình tách biệt, đặt executor name riêng theo hướng dẫn SDK. Tránh thay đổi executor name tùy tiện giữa các lần khởi động vì metrics sẽ không còn gắn với cùng nhóm request như dự kiến.

## 9. Tích hợp CompletableFuture vào luồng Spring

Khi service trả `CompletableFuture`, tầng gọi có thể tiếp tục xử lý theo mô hình bất đồng bộ. Trong Spring MVC, controller có thể trả về future để framework hoàn tất response khi stage kết thúc; hoặc tầng nghiệp vụ có thể nối future với các thao tác tiếp theo.

Không cần bọc một lời gọi `AsyncMethodsClient` trong `CompletableFuture.supplyAsync()` chỉ để làm nó bất đồng bộ. API đã trả future và SDK đã quản lý việc thực thi. Bọc thêm có thể dùng sai executor, tạo thêm thread hoặc làm mất cơ chế điều tiết của SDK.

Không gọi `.get()` hoặc `.join()` ngay trên request thread nếu mục tiêu là không chặn. Hai phương thức này chờ kết quả và có thể làm mất lợi ích của async. Chỉ dùng chúng ở ranh giới thực sự cần đồng bộ, ví dụ một lệnh CLI hoặc một đoạn test; trong luồng web, ưu tiên trả future hoặc nối stage.

Nếu cần xử lý CPU nặng sau khi Slack trả response, có thể dùng `thenApplyAsync` hoặc `thenAcceptAsync` với executor chuyên dụng. Không chạy xử lý nặng trên thread callback của SDK, vì có thể làm chậm các callback khác. Với công việc I/O tiếp theo cũng trả future, dùng `thenCompose` để tiếp tục chuỗi bất đồng bộ.

Một quy trình giao nhận nên lưu trạng thái rõ ràng:

1. Tạo `event_id` và ghi outbox.
2. Worker lấy job, gọi `chat.postMessage` và giữ future.
3. Khi response có `ok:true`, lưu `channel`, `ts` và trạng thái `SENT`.
4. Khi response có `ok:false`, lưu mã lỗi Slack và chuyển job sang trạng thái cần xử lý.
5. Khi future hoàn tất bất thường, phân loại lỗi mạng, HTTP, 429 hoặc lỗi runtime; retry theo chính sách tương ứng.
6. Khi job không thể xử lý sau số lần thử cho phép, chuyển sang dead-letter queue hoặc hàng đợi vận hành.

Không đánh dấu job thành công ngay khi tạo future. Việc tạo future chỉ có nghĩa lời gọi đã được lên lịch hoặc bắt đầu; kết quả giao nhận chỉ được xác nhận khi response Slack đã được kiểm tra.

## 10. Những lỗi thiết kế thường gặp

**Gọi `join()` ngay sau mỗi request.** Cách này biến pipeline thành đồng bộ và giữ request thread chờ mạng. Hãy nối future và chỉ chờ ở nơi thực sự cần kết quả ngay.

**Không kiểm tra `isOk()`.** Future có thể hoàn tất bình thường nhưng response vẫn là lỗi nghiệp vụ. Luôn kiểm tra `isOk()` và `getError()` trước khi đánh dấu gửi thành công.

**Dùng `exceptionally` để trả về timestamp giả.** Điều này che lỗi và khiến hệ thống lưu trạng thái sai. Nếu cần phục hồi, trả một kiểu kết quả có trạng thái `FAILED` rõ ràng.

**Tự retry mọi exception.** `missing_scope`, `channel_not_found` hoặc `invalid_auth` không tự hết khi gửi lại. Chỉ retry lỗi tạm thời và 429 theo `Retry-After`; sửa cấu hình hoặc quyền với lỗi xác định.

**Retry 429 hai lần.** Async client mặc định đã tự retry HTTP 429. Nếu ứng dụng cũng retry mù quáng, có thể tạo nhiều lớp chờ và tăng số lần gửi. Chỉ bật `rejectRateLimitedCalls` khi thật sự cần tự điều khiển retry.

**Tạo hàng nghìn future không giới hạn.** Hàng đợi nội bộ giúp điều tiết tốc độ nhưng không thay thế giới hạn concurrency và backpressure của ứng dụng. Chia batch, giới hạn job đang chạy và dùng hàng đợi bền vững.

**Coi future là hàng đợi bền vững.** `CompletableFuture` sống trong tiến trình. Nếu JVM dừng, future không tự khôi phục. Dùng outbox hoặc message broker cho công việc cần bảo đảm không mất.

**Chia sẻ metrics sai giữa nhiều replica.** Datastore in-memory mặc định không phải kho dữ liệu phân tán. Cấu hình số node hoặc datastore dùng chung phù hợp với kiến trúc triển khai.

## 11. Kiểm thử lời gọi bất đồng bộ

Unit test nên tập trung vào kết quả và chuỗi stage, không cần gọi Slack thật. Có thể mock `AsyncMethodsClient` hoặc bọc client trong interface riêng của ứng dụng để tạo future thành công, response `ok:false` và future thất bại.

Các trường hợp nên kiểm thử:

1. Future hoàn tất với `ok:true`: service trả timestamp và lưu trạng thái `SENT`.
2. Future hoàn tất với `ok:false`: service không đánh dấu gửi thành công và lưu mã lỗi.
3. Future hoàn tất bất thường do lỗi mạng: tầng gọi nhận được lỗi đã phân loại.
4. `thenCompose` chỉ gọi API tiếp theo sau khi bước trước thành công.
5. Một bước phụ thuộc thất bại: không phát sinh lời gọi gửi tiếp theo.
6. `allOf` chỉ báo hoàn tất khi mọi future thành phần đã hoàn tất.
7. `whenComplete` ghi nhận kết quả nhưng không nuốt lỗi gốc.
8. HTTP 429 theo cấu hình mặc định được SDK xử lý tự động.
9. Khi bật `rejectRateLimitedCalls`, callback đọc được `Retry-After` từ cause phù hợp.
10. Response `ok:false` không bị nhầm với HTTP 429.
11. Batch lớn được giới hạn concurrency và không tạo hàng đợi vô hạn.
12. Log không chứa bot token hoặc nội dung nhạy cảm của message.

Integration test nên dùng Slack workspace thử nghiệm và channel sandbox. Kiểm tra response thật, quyền bot, rate limit và thời gian hoàn tất; không dùng token production trong test fixture. Nếu cần mô phỏng 429 hoặc lỗi mạng, ưu tiên mock HTTP server hoặc mock client thay vì tạo tải thật lên workspace.

## 12. Ví dụ áp dụng cho hệ thống thông báo hỗ trợ

Giả sử hệ thống hỗ trợ nhận một sự kiện `INCIDENT_UPDATED`. Dịch vụ Spring tạo một job có `event_id`, xác định channel ID từ chính sách định tuyến và gọi `AsyncMethodsClient.chatPostMessage`. Service trả `CompletableFuture` để worker tiếp tục xử lý job khác trong lúc Slack phản hồi.

Khi future hoàn tất, service kiểm tra `ok`. Nếu thành công, lưu `ts` và trạng thái `SENT`; lần cập nhật tiếp theo có thể dùng timestamp đó để trả lời trong thread. Nếu response có `ok:false`, ghi mã lỗi Slack và đưa job vào trạng thái cần sửa cấu hình hoặc quyền. Nếu future thất bại do HTTP 429, hành vi phụ thuộc cấu hình `rejectRateLimitedCalls`; mặc định SDK tự retry, còn khi bật tùy chọn này ứng dụng đọc `Retry-After` và lên lịch lại job.

Nếu sự kiện cần gửi vào nhiều channel độc lập, tạo một future cho mỗi đích và dùng `allOf` hoặc theo dõi từng future để biết kết quả từng nơi. Không đánh dấu cả batch thành công chỉ vì một channel gửi được. Lưu trạng thái giao nhận riêng theo từng conversation để có thể retry đúng đích còn lỗi.

Với nhiều replica Spring, cấu hình metrics datastore phù hợp để rate limit được theo dõi nhất quán. Dùng outbox hoặc broker để giữ sự kiện qua restart; async client đảm nhiệm lời gọi Web API và điều tiết request, còn hệ thống nghiệp vụ đảm nhiệm tính bền vững, phân công và đối soát.

## Tài liệu tham khảo

- [Slack Java SDK: Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
- [Java: CompletableFuture API](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)

## Kết luận

`AsyncMethodsClient` cung cấp các phương thức Web API trả về `CompletableFuture`, giúp ứng dụng Java/Spring nối các bước xử lý và tiếp tục công việc mà không cần chặn luồng gọi. Hãy dùng `thenApply` để chuyển đổi kết quả, `thenCompose` cho lời gọi phụ thuộc, `allOf` cho nhóm request độc lập và `whenComplete` để quan sát giao nhận. Luôn phân biệt response `ok:false` với future hoàn tất bất thường. Async client có hàng đợi và cơ chế rate limit; mặc định tự retry HTTP 429, còn `rejectRateLimitedCalls` cho phép ứng dụng tự xử lý `Retry-After`. Kết hợp future với outbox, giới hạn concurrency và trạng thái giao nhận rõ ràng để hệ thống không mất cảnh báo khi có lỗi hoặc restart.
