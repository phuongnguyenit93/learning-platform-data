# `MethodsClient` cho lời gọi Web API đồng bộ

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể dùng Slack Java SDK để gọi Slack Web API thay vì tự xây dựng HTTP request cho từng phương thức. `MethodsClient` là client đồng bộ: ứng dụng gọi một phương thức như `chat.postMessage`, chờ Slack trả response, rồi xử lý kết quả ngay trên luồng đang thực thi.

Mô hình này phù hợp với service Spring MVC, worker nền hoặc tác vụ theo lịch khi thời gian gọi Slack có thể nằm trong ngân sách xử lý. Đổi lại, lời gọi đồng bộ chiếm một thread trong suốt thời gian chờ mạng. Cần cấu hình timeout, giới hạn số request đồng thời và phân loại lỗi trước khi tích hợp vào luồng nghiệp vụ.

## `MethodsClient` là gì?

Slack Java SDK cung cấp lớp `Slack` làm điểm truy cập tới các client. Gọi `Slack.getInstance().methods(botToken)` để lấy `MethodsClient` gắn với bot token. Client này cung cấp các phương thức Web API có kiểu dữ liệu Java, ví dụ:

| Phương thức SDK | Slack Web API | Mục đích |
| --- | --- | --- |
| `authTest()` | `auth.test` | Kiểm tra token và thông tin xác thực/workspace |
| `chatPostMessage(...)` | `chat.postMessage` | Gửi message mới hoặc reply vào thread |
| `conversationsInfo(...)` | `conversations.info` | Đọc metadata của một conversation |
| `conversationsReplies(...)` | `conversations.replies` | Đọc message gốc và các reply trong thread |
| `chatUpdate(...)` | `chat.update` | Cập nhật một message do app có quyền sửa |
| `chatDelete(...)` | `chat.delete` | Xóa một message theo quyền và chính sách Slack |

Tên kiểu response tương ứng giúp truy cập dữ liệu có cấu trúc, chẳng hạn `isOk()`, `getError()` hoặc `getTs()`. SDK cũng serialize request và parse JSON response. Ứng dụng vẫn cần hiểu scope, quyền conversation, rate limit và các điều kiện của từng Web API.

`MethodsClient` là client đồng bộ; không nhầm nó với `AsyncMethodsClient` hoặc cơ chế gọi bất đồng bộ của SDK. Nếu gọi từ luồng xử lý không chấp nhận blocking, cần dùng client async hoặc đẩy công việc sang worker phù hợp thay vì chặn event loop.

## Thêm Slack Java SDK và khởi tạo client

Thêm dependency `slack-api-client` vào dự án Maven hoặc Gradle. Ví dụ Maven (dùng một phiên bản đã được nhóm chọn và quản lý tập trung):

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>${slack.sdk.version}</version>
</dependency>
```

Không sao chép phiên bản minh họa từ một bài viết cũ mà không kiểm tra dependency policy của dự án. Giữ các artifact Slack SDK ở phiên bản tương thích với nhau và nâng cấp có kiểm soát.

Token bot nên đến từ secret manager hoặc biến môi trường. Ví dụ cấu hình Spring chỉ tham chiếu tên biến:

```yaml
notification:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
    default-channel-id: ${SLACK_DEFAULT_CHANNEL_ID}
```

Có thể ánh xạ cấu hình bằng `@ConfigurationProperties`:

```java
@ConfigurationProperties(prefix = "notification.slack")
public record SlackProperties(
    String botToken,
    String defaultChannelId
) {}
```

Đăng ký cấu hình qua `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties`. Không commit giá trị token thật vào YAML, không in token ra log và không đưa token vào exception message.

## Khởi tạo `MethodsClient` trong Spring

Với ứng dụng kết nối một workspace, có thể tạo client khi khởi tạo service:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.stereotype.Service;

@Service
public class SlackApiClientProvider {
    private final MethodsClient methods;

    public SlackApiClientProvider(SlackProperties properties) {
        this.methods = Slack.getInstance().methods(properties.botToken());
    }

    public MethodsClient methods() {
        return methods;
    }
}
```

Đây là ví dụ cho một bot token. Với ứng dụng multi-tenant hoặc nhiều Slack installation, không dùng một token mặc định cho tất cả workspace. Hãy lấy token từ installation store theo tenant/workspace đã xác thực, sau đó tạo hoặc quản lý client tương ứng. Cần có chính sách cache và thu hồi client khi installation bị gỡ hoặc token bị thay thế; không dùng dữ liệu người dùng gửi lên để chọn tùy ý token.

Giữ token trong provider giúp các service nghiệp vụ không phải nhận token như tham số tùy tiện. Khi cấu hình thay đổi, cập nhật credential qua quy trình OAuth/installation và secret store, rồi làm mới client theo vòng đời được kiểm soát.

## Kiểm tra xác thực với `auth.test`

Sau khi khởi tạo, có thể gọi `auth.test` để xác nhận token đang đại diện cho bot và workspace nào. Đây là bước hữu ích khi triển khai hoặc chẩn đoán cấu hình:

```java
import com.slack.api.methods.response.auth.AuthTestResponse;
import com.slack.api.methods.SlackApiException;
import java.io.IOException;

public void verifyToken(MethodsClient methods)
        throws IOException, SlackApiException {
    AuthTestResponse response = methods.authTest();

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack auth.test failed: " + response.getError());
    }

    log.info("Slack installation verified for team {}", response.getTeamId());
}
```

Chỉ log metadata không nhạy cảm cần cho vận hành, chẳng hạn team ID hoặc bot user ID nếu chính sách cho phép. Không log access token. `auth.test` xác nhận token hợp lệ và ngữ cảnh xác thực; nó không chứng minh bot có quyền gửi vào mọi channel hoặc đã được cấp mọi scope cần thiết.

## Gửi message đồng bộ bằng `chatPostMessage`

`chatPostMessage` gửi message tới conversation được chỉ định bằng channel ID. Ví dụ:

```java
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.methods.SlackApiException;
import java.io.IOException;

public String sendAlert(MethodsClient methods, String channelId, String text)
        throws IOException, SlackApiException {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }

    return response.getTs();
}
```

`channelId` phải là ID conversation mà token có quyền truy cập. Không dùng tên hiển thị như `#alerts` làm định danh bền vững. Với channel riêng tư, bot thường phải được mời vào channel. Scope gửi tin cơ bản thường là `chat:write`; các loại conversation hoặc hành vi khác có thể cần scope và quyền bổ sung.

Response chứa `ts` của message vừa gửi. Nếu nghiệp vụ cần tiếp tục trao đổi trong thread, lưu giá trị này làm root timestamp. Không tạo timestamp bằng đồng hồ ứng dụng.

## Gửi reply vào thread

Khi cần gửi cập nhật trong cùng thread, dùng `.threadTs(rootTs)`. `rootTs` là `ts` của message gốc, không phải timestamp của reply gần nhất:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootTs)
    .text("Đã khắc phục và đang theo dõi hệ thống."));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

String replyTs = response.getTs();
threadStore.saveReply(channelId, rootTs, replyTs, incidentId);
```

Mỗi reply có `ts` riêng, nhưng tất cả reply trong thread dùng chung `thread_ts` của message gốc. Lưu timestamp dưới dạng chuỗi để tránh làm tròn phần thập phân. Khi sửa hoặc xóa một message cụ thể, dùng `ts` của chính message đó.

## Đọc metadata và nội dung thread

`MethodsClient` cung cấp các phương thức typed cho những API conversation. Ví dụ đọc metadata channel:

```java
ConversationsInfoResponse info = methods.conversationsInfo(request -> request
    .channel(channelId));

if (!info.isOk()) {
    throw new SlackDeliveryException(info.getError());
}

Conversation channel = info.getChannel();
log.info("Slack channel metadata refreshed: {}", channel.getName());
```

Ví dụ đọc thread:

```java
ConversationsRepliesResponse replies = methods.conversationsReplies(request -> request
    .channel(channelId)
    .ts(rootTs));

if (!replies.isOk()) {
    throw new SlackDeliveryException(replies.getError());
}

for (Message message : replies.getMessages()) {
    processMessage(message.getTs(), message.getText());
}
```

Các ví dụ trên minh họa response typed; hãy import model tương ứng từ package của phiên bản SDK dự án đang dùng. `conversations.replies` có thể trả kết quả phân trang. Với thread dài, đọc tiếp bằng cursor cho đến khi hết trang; không giả định response đầu tiên chứa toàn bộ lịch sử. API đọc cũng cần scope phù hợp với loại conversation và quyền của installation.

## Đồng bộ nghĩa là chờ response trên cùng luồng

Khi gọi `MethodsClient`, luồng Java thực thi lời gọi sẽ chờ kết quả mạng. Nếu Slack phản hồi chậm, thread xử lý request Spring MVC hoặc worker đang gọi cũng bị giữ trong khoảng thời gian đó. Điều này ảnh hưởng tới throughput nếu ứng dụng gửi nhiều cảnh báo đồng thời.

Một luồng gửi đồng bộ thường có các bước:

1. Lấy installation và `MethodsClient` đúng workspace.
2. Kiểm tra route và nội dung trước khi gọi Slack.
3. Gọi phương thức Web API đồng bộ.
4. Chờ response hoặc exception.
5. Phân loại kết quả, lưu `ts` nếu thành công và phát tín hiệu lỗi nếu thất bại.

Không gọi Web API đồng bộ trong event loop của WebFlux hoặc trong một callback cần không blocking. Với tải cao, có thể đưa cảnh báo vào queue và để worker có giới hạn concurrency thực hiện lời gọi. Cách này tách thời gian phản hồi HTTP của ứng dụng khỏi thời gian Slack xử lý.

## Xử lý response, exception và lỗi Slack

Có hai nhóm kết quả cần xem xét:

- Lỗi transport hoặc thực thi, ví dụ timeout, DNS, TLS hoặc mất kết nối; SDK có thể ném `IOException`.
- Lỗi API hoặc quyền, ví dụ `missing_scope`, `channel_not_found`, `not_in_channel` hoặc `invalid_auth`; kiểm tra response và exception theo phiên bản SDK để lấy mã lỗi Slack.

Một mẫu xử lý ở tầng service:

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message));

    if (!response.isOk()) {
        handleSlackError(response.getError());
        return;
    }

    deliveryStore.markSent(eventId, response.getTs());
} catch (SlackApiException e) {
    // Ghi mã lỗi và thông tin response đã làm sạch theo SDK version.
    deliveryStore.markFailed(eventId, "SLACK_API_ERROR");
    throw e;
} catch (IOException e) {
    // Lỗi truyền tải; kết quả gửi có thể chưa xác định nếu timeout.
    deliveryStore.markUnknown(eventId);
    throw e;
}
```

Đây là khung minh họa: `handleSlackError` và `deliveryStore` là thành phần nội bộ. Tùy SDK version, lỗi API có thể được biểu diễn qua response không thành công hoặc `SlackApiException`; hãy xử lý cả hai con đường mà phiên bản đang dùng cung cấp. Không giả định mọi exception đều có nghĩa Slack chắc chắn chưa nhận message.

| Lỗi hoặc tín hiệu | Hành động |
| --- | --- |
| `missing_scope` | Bổ sung đúng OAuth scope và cài đặt lại app để installation được cấp quyền |
| `not_in_channel` | Kiểm tra channel membership và mời bot nếu nghiệp vụ yêu cầu |
| `channel_not_found` | Kiểm tra channel ID và workspace context; không tự thay channel theo tên |
| `invalid_auth` / `token_revoked` | Kiểm tra installation và secret store; dừng retry cho tới khi credential được sửa |
| HTTP `429` | Tôn trọng `Retry-After` và retry có giới hạn |
| Timeout / lỗi mạng | Đánh dấu kết quả chưa xác định khi cần; đối soát hoặc dùng cơ chế chống gửi trùng trước khi phát lại |
| HTTP `5xx` | Retry có backoff và jitter trong giới hạn |

Không retry vô hạn lỗi quyền, token hoặc channel. Với `429`, cần chờ khoảng thời gian Slack chỉ định. Với timeout sau khi gửi, Slack có thể đã tạo message nhưng response bị mất; lưu correlation ID và trạng thái để tránh phát cảnh báo trùng.

## Timeout, concurrency và rate limit

Vì `MethodsClient` là đồng bộ, timeout là một phần của thiết kế. Cấu hình HTTP client/Slack SDK theo khả năng của phiên bản SDK, đặt connect timeout và read/request timeout hợp lý, đồng thời giới hạn số request đồng thời. Không dùng giá trị timeout dài tùy tiện trong request thread.

Slack áp dụng rate limit theo phương thức và ngữ cảnh workspace. Khi nhận HTTP `429`, tôn trọng `Retry-After`. Nếu gửi nhiều cảnh báo, dùng queue, giới hạn concurrency, gom nhóm cảnh báo lặp và áp dụng cooldown để giảm nhiễu. Với lỗi tạm thời khác, dùng exponential backoff có jitter và số lần thử tối đa.

Không sleep trực tiếp trong request thread để chờ retry dài. Hãy lên lịch retry ở worker hoặc message queue, giữ trạng thái sự kiện và bảo đảm một sự kiện không bị nhiều worker phát đồng thời ngoài ý muốn.

## Kiểm thử `MethodsClient` trong ứng dụng Spring

Tách lớp gửi Slack khỏi nghiệp vụ để có thể mock client trong unit test. Các kiểm thử nên bao gồm:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| `auth.test` thành công | Installation và workspace context được ghi nhận |
| Token không hợp lệ | Khởi tạo/kiểm tra xác thực thất bại; không log token |
| `chat.postMessage` thành công | Đánh dấu gửi thành công và lưu `response.ts` |
| API trả `missing_scope` | Ghi nhận lỗi quyền; không retry liên tục |
| Channel không truy cập được | Báo lỗi route và giữ nguyên đích cấu hình |
| Gửi reply trong thread | Request dùng root timestamp đã lưu |
| Đọc thread nhiều trang | Worker tiếp tục theo cursor tới khi hết kết quả |
| HTTP `429` | Retry được trì hoãn theo `Retry-After` |
| Timeout sau request | Trạng thái được xử lý như kết quả chưa xác định |
| Nhiều cảnh báo cùng lúc | Concurrency bị giới hạn và không vượt rate limit đã thiết kế |

Integration test nên chạy với Slack workspace thử nghiệm và token có scope tối thiểu. Kiểm tra message thực sự đến đúng channel/thread, đồng thời xác nhận token và payload không xuất hiện trong log. Không dùng token production trong unit test hoặc fixture.

## Nguyên tắc triển khai

- Dùng `Slack.getInstance().methods(token)` để tạo `MethodsClient` đồng bộ.
- Quản lý bot token bằng secret manager và gắn client với đúng installation/workspace.
- Dùng channel ID, không dùng tên hiển thị làm khóa định tuyến.
- Kiểm tra response `isOk()` và xử lý `SlackApiException`/`IOException` theo phiên bản SDK.
- Lưu `ts` trả về khi gửi message gốc; dùng `thread_ts` root khi gửi reply.
- Lưu timestamp dạng chuỗi và phân biệt timestamp của từng message với root timestamp.
- Đặt timeout, giới hạn concurrency và không block event loop.
- Tôn trọng `Retry-After`, retry có giới hạn và tránh phát trùng sau timeout.
- Kiểm thử bằng mock cho luồng lỗi và workspace thử nghiệm cho hành vi thật của Slack.

`MethodsClient` giúp Java/Spring gọi Slack Web API bằng các phương thức và response có kiểu dữ liệu rõ ràng. Khi quản lý đúng token theo installation, hiểu đặc tính blocking và kiểm tra đầy đủ response, exception, timeout cùng rate limit, ứng dụng có thể gửi và quản lý thông báo Slack đáng tin cậy trong luồng đồng bộ.
