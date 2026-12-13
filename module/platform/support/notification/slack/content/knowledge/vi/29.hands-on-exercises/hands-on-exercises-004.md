# Theo dõi tiến trình bằng một tin cha cùng các cập nhật trong thread

## 1. Mục tiêu bài thực hành

Trong bài lab này, bạn xây dựng một luồng thông báo tiến trình cho ứng dụng Java/Spring. Mỗi tác vụ chỉ tạo **một message gốc** trong Slack channel. Các mốc tiến độ, cảnh báo và kết quả cuối cùng được gửi thành reply trong cùng thread của message đó.

Bài thực hành kết hợp các năng lực của module `SUPPORT_NOTIFICATION_SLACK`: gửi message bằng Web API và Slack Java SDK, định tuyến channel, quản lý `thread_ts`, bảo vệ token, xử lý lỗi/rate limit, lưu delivery state và kiểm thử sender.

Sau khi hoàn thành, bạn có thể:

- Tạo message gốc và lưu `channel` cùng `ts` do Slack trả về.
- Gửi nhiều reply vào cùng thread bằng `thread_ts` của message gốc.
- Lưu `ts` riêng cho từng reply mà không làm mất `root_ts`.
- Chống tạo reply trùng khi event nghiệp vụ được phát lại.
- Xử lý timeout không rõ kết quả và retry có kiểm soát.
- Kiểm thử thứ tự gửi, thread routing, trạng thái và lỗi Slack.

## 2. Bối cảnh bài toán

Một hệ thống hỗ trợ chạy tác vụ kiểm tra và xử lý incident. Một tác vụ có thể kéo dài vài phút và phát sinh nhiều mốc:

1. Tác vụ được tiếp nhận.
2. Hệ thống bắt đầu kiểm tra.
3. Phát hiện vấn đề và nhóm vận hành đang điều tra.
4. Biện pháp khắc phục được áp dụng.
5. Tác vụ hoàn tất hoặc thất bại.

Nếu mỗi mốc tạo một message mới trong channel, channel sẽ nhanh chóng bị lấp đầy bởi nhiều thông báo thuộc cùng một công việc. Người đọc khó tìm được tiến trình của một tác vụ và các cập nhật dễ bị tách rời.

Thiết kế cần xây dựng:

```text
#support-ops
└── Message gốc: [RUN-4821] Đang xử lý incident billing-api
    ├── Reply 1: Đã tiếp nhận yêu cầu và bắt đầu kiểm tra.
    ├── Reply 2: Xác nhận lỗi ở phiên bản mới; đang rollback.
    ├── Reply 3: Rollback hoàn tất; tỷ lệ lỗi đang giảm.
    └── Reply 4: Đã phục hồi; theo dõi hoàn tất.
```

Mỗi tác vụ có một thread riêng. Người vận hành mở message gốc để xem tóm tắt, sau đó mở thread để đọc toàn bộ tiến trình theo thứ tự.

## 3. Phạm vi và quy tắc của bài lab

Xây dựng notification service với các quy tắc:

- Một `notificationId` tương ứng một message gốc.
- Message gốc được gửi đến channel đã cấu hình và được allowlist.
- Mọi progress update dùng `thread_ts = root_ts`.
- Không dùng timestamp của reply gần nhất làm `thread_ts` cho reply tiếp theo.
- Mỗi update có `sequence` tăng dần và `eventKey` ổn định.
- Một event nghiệp vụ được nhận lặp không tạo thêm reply.
- Chỉ đánh dấu `SENT` sau khi Slack xác nhận và ứng dụng lưu được message reference.
- Timeout sau khi request đã gửi nhưng chưa nhận response phải được coi là kết quả chưa xác định (`UNKNOWN`).
- Chỉ broadcast reply ra channel khi có yêu cầu nghiệp vụ rõ ràng.

Trong bài lab, dùng Slack workspace thử nghiệm và channel riêng, ví dụ `#support-ops-lab`. Không dùng dữ liệu khách hàng hoặc incident thật.

## 4. Chuẩn bị Slack app và Java project

### 4.1. Cấu hình Slack app

Tạo Slack app cho workspace thử nghiệm, thêm bot OAuth scope `chat:write`, cài đặt app vào workspace và mời bot vào channel thử nghiệm. Nếu app đã có scope nhưng vừa thay đổi cấu hình, thực hiện lại bước cài đặt theo yêu cầu của Slack.

Lấy channel ID từ Slack hoặc từ quy trình quản trị workspace. Trong ứng dụng, lưu channel ID, không phụ thuộc vào tên channel để gửi message lâu dài.

Không ghi bot token vào source code, file YAML được commit hoặc log. Đưa token vào secret manager hoặc biến môi trường của môi trường chạy thử.

### 4.2. Dependencies

Ví dụ với Maven, dùng phiên bản Slack Java SDK tương thích với Java/Spring project của bạn:

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>${slack-sdk.version}</version>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

`${slack-sdk.version}` là property do dự án quản lý. Hãy pin một phiên bản SDK cụ thể đã được kiểm tra thay vì dùng version động. Nếu project đã dùng Spring Boot dependency management, để BOM quản lý các dependency Spring tương ứng.

## 5. Thiết kế luồng tổng thể

Luồng xử lý gồm một bước tạo thread và nhiều bước gửi reply:

```mermaid
sequenceDiagram
    participant Job as Job / Incident service
    participant Notify as Notification service
    participant DB as Delivery database
    participant Slack as Slack Web API

    Job->>Notify: Start notification (notificationId)
    Notify->>DB: Create ROOT_PENDING
    Notify->>Slack: chat.postMessage(channel, root text)
    Slack-->>Notify: ok=true, channel, ts
    Notify->>DB: Save root_ts, status=ACTIVE

    Job->>Notify: Progress event #1
    Notify->>DB: Insert update event if absent
    Notify->>Slack: chat.postMessage(channel, thread_ts=root_ts)
    Slack-->>Notify: ok=true, reply ts
    Notify->>DB: Save reply ts, update status

    Job->>Notify: Final event
    Notify->>DB: Insert final event if absent
    Notify->>Slack: chat.postMessage(channel, thread_ts=root_ts)
    Slack-->>Notify: ok=true, reply ts
    Notify->>DB: Mark notification COMPLETED
```

Database lưu trạng thái và message reference. Slack là nơi hiển thị hội thoại; database là nơi ứng dụng bảo đảm idempotency, thứ tự nghiệp vụ và khả năng phục hồi.

## 6. Hiểu đúng `ts` và `thread_ts`

Khi gọi `chat.postMessage` để tạo message gốc, Slack trả `channel` và `ts`. Timestamp này trở thành `root_ts` của thread.

Khi gọi `chat.postMessage` để gửi reply:

- `channel` vẫn là channel của message gốc.
- `thread_ts` phải bằng `root_ts`.
- Response trả `ts` mới của reply.
- Lưu reply `ts` vào bản ghi update tương ứng.

Ví dụ:

```text
Root message:
  channel = C012ABCDEF
  ts      = 1797150000.000100

Reply 1:
  channel   = C012ABCDEF
  thread_ts = 1797150000.000100
  ts        = 1797150100.000200

Reply 2:
  channel   = C012ABCDEF
  thread_ts = 1797150000.000100
  ts        = 1797150200.000300
```

Reply 2 vẫn dùng timestamp của message gốc, không dùng `1797150100.000200`. Nếu dùng timestamp của reply 1, bạn có thể tạo một thread khác hoặc gắn reply sai cấu trúc mong muốn.

Lưu tất cả timestamp Slack dưới dạng chuỗi. Không chuyển sang `double` hoặc tự tạo timestamp từ đồng hồ ứng dụng.

## 7. Xác định dữ liệu nghiệp vụ

Một notification thread cần tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| `notification_id` | ID nội bộ của thread progress |
| `workspace_id` | Slack workspace đã được chọn |
| `channel_id` | Conversation nhận message |
| `root_ts` | Timestamp message gốc; có sau khi Slack chấp nhận root |
| `status` | Trạng thái vòng đời notification |
| `last_sequence` | Số thứ tự update đã được xử lý |
| `created_at` | Thời điểm tạo notification |
| `completed_at` | Thời điểm kết thúc nếu có |

Mỗi progress update có:

| Trường | Ý nghĩa |
|---|---|
| `update_id` | ID nội bộ của update |
| `notification_id` | Thread mà update thuộc về |
| `event_key` | Khóa idempotency của event nguồn |
| `sequence` | Thứ tự update trong tiến trình |
| `message_text` | Nội dung đã render để gửi |
| `message_ts` | Timestamp của reply sau khi Slack xác nhận |
| `status` | `PENDING`, `SENDING`, `SENT`, `UNKNOWN` hoặc `FAILED` |
| `created_at` | Thời điểm event được ghi nhận |
| `sent_at` | Thời điểm reply được xác nhận |

Không gộp `root_ts` và `message_ts` vào một trường chung. `root_ts` xác định thread; `message_ts` xác định từng reply.

### Java records và repository contract

Các record dưới đây thống nhất kiểu dữ liệu được dùng trong những ví dụ tiếp theo:

```java
import java.util.Optional;

public record ProgressNotification(
    String notificationId,
    String workspaceId,
    String channelId,
    String serviceName,
    String jobId,
    String environment,
    String correlationRef
) {}

public record ProgressUpdate(
    String notificationId,
    String eventKey,
    long sequence,
    String updateType,
    String title,
    String summary
) {}

public record ThreadReference(
    String notificationId,
    String channelId,
    String rootTs,
    String status,
    long lastSequence
) {}

public record StoredProgressUpdate(
    ProgressUpdate update,
    String status
) {}

public interface ProgressRepository {
    Optional<ThreadReference> findByNotificationId(String notificationId);
    void createRootPending(ProgressNotification notification);
    void markRootPosted(String notificationId, String channelId, String rootTs);
    void markRootUnknown(String notificationId, String reasonCode);
    void markRootFailed(String notificationId, String reasonCode);
    boolean insertUpdateIfAbsent(ProgressUpdate update);
    Optional<StoredProgressUpdate> claimNextPendingUpdate(String notificationId);
    void markUpdateSent(String eventKey, String messageTs);
    void markUpdateUnknown(String eventKey, String reasonCode);
    void markUpdateFailed(String eventKey, String reasonCode);
}

public interface ProgressRenderer {
    String renderRoot(ProgressNotification notification);
    String renderUpdate(ProgressUpdate update);
}
```

Trong database, `notification_id` có thể dùng UUID; ví dụ Java dùng `String` để dễ đọc và thuận tiện cho test. Nếu chọn UUID trong project, đổi đồng nhất kiểu của record, repository và parameter.

## 8. Tạo schema database

Ví dụ PostgreSQL:

```sql
CREATE TABLE slack_progress_thread (
    notification_id UUID PRIMARY KEY,
    workspace_id    VARCHAR(80) NOT NULL,
    channel_id      VARCHAR(80) NOT NULL,
    root_ts         VARCHAR(40),
    status          VARCHAR(24) NOT NULL,
    last_sequence   BIGINT NOT NULL DEFAULT 0,
    correlation_ref VARCHAR(80) NOT NULL UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL,
    completed_at    TIMESTAMPTZ
);

CREATE UNIQUE INDEX uq_slack_progress_root
    ON slack_progress_thread (workspace_id, channel_id, root_ts)
    WHERE root_ts IS NOT NULL;

CREATE TABLE slack_progress_update (
    update_id       UUID PRIMARY KEY,
    notification_id UUID NOT NULL REFERENCES slack_progress_thread(notification_id),
    event_key       VARCHAR(180) NOT NULL UNIQUE,
    sequence_no     BIGINT NOT NULL,
    update_type     VARCHAR(40) NOT NULL,
    message_text    TEXT NOT NULL,
    message_ts      VARCHAR(40),
    status          VARCHAR(24) NOT NULL,
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL,
    sent_at         TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    UNIQUE (notification_id, sequence_no)
);
```

Unique constraint trên `event_key` ngăn cùng một event nguồn tạo hai update. Unique constraint `(notification_id, sequence_no)` bảo đảm một vị trí tiến độ chỉ có một update. Nếu hệ thống có nhiều workspace, giữ `workspace_id` trong thread để đối chiếu đúng installation và channel.

Trong production, có thể bổ sung bảng outbox và attempt history để lưu request lifecycle riêng. Không lưu bot token hoặc webhook URL trong các bảng này.

## 9. Định nghĩa trạng thái notification

Một state machine đơn giản:

| Trạng thái | Ý nghĩa |
|---|---|
| `ROOT_PENDING` | Đã tạo delivery nội bộ, chưa có xác nhận message gốc |
| `ROOT_UNKNOWN` | Request tạo root timeout hoặc mất response |
| `ACTIVE` | Root đã được xác nhận và có thể nhận reply |
| `COMPLETING` | Đã nhận kết quả nghiệp vụ cuối, đang gửi reply kết thúc |
| `COMPLETED` | Reply kết thúc đã được Slack xác nhận và lưu |
| `FAILED` | Tác vụ kết thúc thất bại theo nghiệp vụ hoặc không thể tiếp tục gửi |
| `CANCELLED` | Notification bị hủy theo yêu cầu nghiệp vụ |

Trạng thái update riêng biệt:

| Trạng thái update | Ý nghĩa |
|---|---|
| `PENDING` | Đã lưu update, chờ gửi |
| `SENDING` | Worker đã claim và bắt đầu gửi |
| `UNKNOWN` | Slack có thể đã nhận reply nhưng ứng dụng chưa có response xác nhận |
| `SENT` | Đã có response thành công và lưu `message_ts` |
| `FAILED` | Lỗi rõ ràng không thể retry nếu chưa sửa nguyên nhân |

Không chuyển thread sang `ACTIVE` trước khi đã lưu `root_ts`. Không chuyển update sang `SENT` chỉ vì HTTP status là 200; cần xác minh `ok: true`, `channel` và `ts` từ Slack response.

## 10. Cấu hình destination an toàn

Khai báo destination logic trong cấu hình Spring:

```yaml
slack:
  progress:
    enabled: true
    destination-key: support-ops-lab
    workspace-id: ${SLACK_WORKSPACE_ID}
    channel-id: ${SLACK_PROGRESS_CHANNEL_ID}
    broadcast-final-update: false
```

Các ID là cấu hình theo workspace thử nghiệm. `SLACK_BOT_TOKEN` được nạp riêng từ secret manager hoặc biến môi trường. Không cho API caller truyền `channel_id` tùy ý vào command; service tự resolve destination key thành workspace/channel đã được allowlist.

Khi triển khai nhiều workspace, credential phải được lấy theo workspace đã xác thực. Không dùng một bot token mặc định cho mọi installation.

## 11. Tạo cấu hình MethodsClient

Ví dụ Spring configuration:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackClientConfiguration {
    @Bean
    MethodsClient slackMethodsClient(
            @Value("${SLACK_BOT_TOKEN}") String botToken) {
        return Slack.getInstance().methods(botToken);
    }
}
```

Trong cấu hình Spring, cách tham chiếu property có thể dùng `slack.bot-token` trỏ đến secret provider. Ví dụ dùng placeholder trực tiếp để làm rõ nguồn token; không đặt token literal trong annotation hoặc source. `MethodsClient` được tái sử dụng, không tạo mới cho mỗi reply.

## 12. Tạo gateway gửi root và reply

Để dễ kiểm thử, tách Slack SDK khỏi service nghiệp vụ bằng interface:

```java
public record SlackMessageRef(String channelId, String ts) {}

public interface SlackThreadGateway {
    SlackMessageRef postRoot(String channelId, String text)
        throws java.io.IOException, com.slack.api.methods.SlackApiException;

    SlackMessageRef postReply(String channelId, String rootTs, String text,
                              boolean broadcast)
        throws java.io.IOException, com.slack.api.methods.SlackApiException;
}
```

Adapter dùng Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public final class SlackWebApiThreadGateway implements SlackThreadGateway {
    private final MethodsClient methods;

    public SlackWebApiThreadGateway(MethodsClient methods) {
        this.methods = methods;
    }

    @Override
    public SlackMessageRef postRoot(String channelId, String text)
            throws java.io.IOException, com.slack.api.methods.SlackApiException {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
            .mrkdwn(true)
            .unfurlLinks(false)
            .unfurlMedia(false));

        return requireMessageRef(response);
    }

    @Override
    public SlackMessageRef postReply(
            String channelId, String rootTs, String text, boolean broadcast)
            throws java.io.IOException, com.slack.api.methods.SlackApiException {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .threadTs(rootTs)
            .text(text)
            .mrkdwn(true)
            .replyBroadcast(broadcast)
            .unfurlLinks(false)
            .unfurlMedia(false));

        return requireMessageRef(response);
    }

    private SlackMessageRef requireMessageRef(ChatPostMessageResponse response) {
        if (response == null || !response.isOk()) {
            if (response == null) {
                throw new SlackOutcomeUnknownException("empty_response");
            }
            String error = response.getError();
            throw new SlackMessageRejectedException(error);
        }
        if (response.getChannel() == null || response.getTs() == null) {
            throw new SlackOutcomeUnknownException("message_reference_missing");
        }
        return new SlackMessageRef(response.getChannel(), response.getTs());
    }
}
```

`SlackMessageRejectedException` và `SlackOutcomeUnknownException` là exception của ứng dụng. `MethodsClient.chatPostMessage` có thể ném `IOException` hoặc `SlackApiException`, vì vậy gateway khai báo hai checked exception này để lớp điều phối phân loại lỗi. Trong implementation đầy đủ, adapter cần phân biệt API rejection rõ ràng với lỗi transport/timeout; không chuyển mọi exception thành `FAILED`. Nếu response không có `channel` hoặc `ts` dù có vẻ thành công, giữ trạng thái cần đối soát vì Slack có thể đã tạo message.

## 13. Render message gốc

Message gốc nên chứa tóm tắt đủ để người đọc hiểu tác vụ mà không cần mở thread. Ví dụ:

```text
*Đang xử lý incident* — `billing-api`
Mã tác vụ: `RUN-4821`
Môi trường: production
Trạng thái: Đang tiếp nhận
Các mốc tiếp theo sẽ được cập nhật trong thread này.
Ref: `progress-8f3a2c`
```

`Ref` là correlation marker nội bộ không nhạy cảm, giúp đối soát nếu request gửi root timeout và response bị mất. Không đưa token, dữ liệu khách hàng hoặc thông tin bí mật vào marker.

Ví dụ renderer:

```java
public String renderRoot(ProgressNotification notification) {
    return "*Đang xử lý incident* — `" + escapeCode(notification.serviceName()) + "`\n"
        + "Mã tác vụ: `" + escapeCode(notification.jobId()) + "`\n"
        + "Môi trường: " + escapeMrkdwn(notification.environment()) + "\n"
        + "Trạng thái: Đang tiếp nhận\n"
        + "Các mốc tiếp theo sẽ được cập nhật trong thread này.\n"
        + "Ref: `" + notification.correlationRef() + "`";
}
```

`escapeCode` và `escapeMrkdwn` là helper do ứng dụng định nghĩa để escape dữ liệu động theo vị trí chèn. Không giả định JSON escaping tự động bảo vệ cú pháp Slack mrkdwn. Với dữ liệu không tin cậy, giới hạn độ dài và không cho phép chèn mention ngoài policy.

## 14. Tạo message gốc và lưu `root_ts`

Quy trình tạo root:

1. Tạo `notification_id` và `correlation_ref` ổn định.
2. Ghi bản ghi `ROOT_PENDING` vào database.
3. Render nội dung root từ dữ liệu nghiệp vụ đã xác thực.
4. Gọi `postRoot(channelId, text)`.
5. Kiểm tra Slack response thành công.
6. Lưu `channel` và `ts` trả về thành `channel_id` và `root_ts`.
7. Chuyển trạng thái sang `ACTIVE`.

Không gửi progress reply nếu root chưa có `root_ts`. Nếu không có root reference, ứng dụng chưa biết thread nào là đích nhận.

Ví dụ service ở mức skeleton:

```java
public ThreadReference start(ProgressNotification notification)
        throws java.io.IOException, com.slack.api.methods.SlackApiException {
    ThreadReference existing = repository.findByNotificationId(
        notification.notificationId()).orElse(null);
    if (existing != null) {
        if (existing.rootTs() != null) {
            return existing;
        }
        throw new ReconciliationRequiredException("root_creation_not_confirmed");
    }

    repository.createRootPending(notification);
    String text = renderer.renderRoot(notification);
    SlackMessageRef root;
    try {
        root = gateway.postRoot(notification.channelId(), text);
    } catch (SlackOutcomeUnknownException unknown) {
        repository.markRootUnknown(notification.notificationId(), "root_post_unknown");
        throw unknown;
    } catch (SlackMessageRejectedException rejected) {
        repository.markRootFailed(notification.notificationId(), rejected.getCode());
        throw rejected;
    }

    repository.markRootPosted(
        notification.notificationId(), root.channelId(), root.ts()
    );
    return repository.findByNotificationId(notification.notificationId())
        .orElseThrow();
}
```

`ThreadReference`, `ProgressNotification`, `repository` và `renderer` là abstraction của ứng dụng. `ReconciliationRequiredException` là exception nghiệp vụ do ứng dụng định nghĩa để chặn việc tạo root mới khi attempt cũ chưa được xác minh. Ví dụ thể hiện luồng chính; implementation cần transaction ngắn cho thao tác database, unique constraint cho notification ID và xử lý `ROOT_UNKNOWN` khi Slack có thể đã nhận request nhưng client timeout. Nếu hai request start đồng thời, thao tác tạo `ROOT_PENDING` phải là insert-if-absent/claim nguyên tử; request thua cuộc cần đọc lại bản ghi hiện có.

## 15. Gửi một progress update vào đúng thread

Khi nhận progress event, chỉ ghi event vào database với idempotency key. Worker gửi update sẽ claim bản ghi kế tiếp, tải `channel_id` và `root_ts` từ thread đã lưu, rồi mới gọi Slack. Không lấy channel hoặc thread timestamp từ event caller một cách tùy ý.

```java
public void acceptUpdate(ProgressUpdate update) {
    repository.insertUpdateIfAbsent(update);
    // Duplicate event không tạo row mới; worker vẫn xử lý row PENDING đã có.
}

public void dispatchNextUpdate(String notificationId)
        throws java.io.IOException, com.slack.api.methods.SlackApiException {
    StoredProgressUpdate stored = repository.claimNextPendingUpdate(notificationId)
        .orElse(null);
    if (stored == null) {
        return;
    }

    ProgressUpdate update = stored.update();
    ThreadReference thread = repository.findByNotificationId(notificationId)
        .orElseThrow(() -> new IllegalStateException("notification_not_found"));
    if (thread.rootTs() == null || !"ACTIVE".equals(thread.status())) {
        throw new IllegalStateException("thread_not_ready");
    }

    String text = renderer.renderUpdate(update);
    try {
        SlackMessageRef reply = gateway.postReply(
            thread.channelId(), thread.rootTs(), text, false
        );
        repository.markUpdateSent(update.eventKey(), reply.ts());
    } catch (SlackOutcomeUnknownException unknown) {
        repository.markUpdateUnknown(update.eventKey(), "thread_reply_unknown");
        throw unknown;
    } catch (SlackMessageRejectedException rejected) {
        repository.markUpdateFailed(update.eventKey(), rejected.getCode());
        throw rejected;
    }
}
```

Trong production, `claimNextPendingUpdate` phải dùng transaction/lease để chỉ một worker claim được update kế tiếp; commit việc claim trước khi gọi Slack. Không giữ transaction mở khi gọi Slack. Nếu worker chết sau khi Slack chấp nhận reply nhưng trước khi lưu `reply.ts`, lease hết hạn phải đưa attempt vào reconciliation và update chuyển sang `UNKNOWN` nếu kết quả không xác định. Gateway nên chuyển các lỗi transport có thể xảy ra sau khi request đã được gửi thành `SlackOutcomeUnknownException`; không coi mọi `IOException` là chắc chắn chưa có side effect.

## 16. Render nội dung progress update

Các update nên ngắn, có số thứ tự và mốc thời gian nghiệp vụ khi cần. Ví dụ:

```text
*Cập nhật #2 — Đang khắc phục*
Đã xác nhận lỗi bắt đầu sau khi triển khai phiên bản `2026.12.13.2`.
Nhóm đang rollback và theo dõi tỷ lệ lỗi.
```

Ví dụ renderer:

```java
public String renderUpdate(ProgressUpdate update) {
    return "*Cập nhật #" + update.sequence() + " — "
        + escapeMrkdwn(update.title()) + "*\n"
        + escapeMrkdwn(update.summary()) + "\n"
        + "Ref: `" + update.eventKey() + "`";
}
```

`eventKey` cần là mã không nhạy cảm, ổn định và đủ ngắn để tìm trong thread nếu cần đối soát. Không dùng toàn bộ payload event làm correlation marker.

Không gửi stack trace hoặc log đầy đủ vào thread. Hãy gửi thông tin tóm tắt, mức độ ảnh hưởng và link tới hệ thống nội bộ có quyền truy cập phù hợp.

## 17. Bảo đảm thứ tự cập nhật

Nếu nhiều worker xử lý update đồng thời, update #3 có thể được gửi trước update #2. Để tránh đảo thứ tự:

- Mỗi notification có `sequence_no` tăng dần.
- Unique constraint `(notification_id, sequence_no)` ngăn hai update chiếm cùng vị trí.
- Worker chỉ claim update có sequence kế tiếp sau `last_sequence` đã gửi.
- Cập nhật `last_sequence` sau khi reply được xác nhận và lưu `message_ts`.
- Dùng row lock, optimistic version hoặc partition theo `notification_id` để serialize gửi trong một thread.

Slack không cung cấp transaction bao trùm nhiều `chat.postMessage`. Nếu update #2 timeout không rõ kết quả, không nên gửi #3 ngay khi chưa đối soát #2; nếu không, thread có thể vừa thiếu vừa đảo thứ tự.

Ví dụ điều kiện claim ở database:

```sql
SELECT u.*
FROM slack_progress_update u
JOIN slack_progress_thread t
  ON t.notification_id = u.notification_id
WHERE u.notification_id = :notification_id
  AND u.sequence_no = t.last_sequence + 1
  AND u.status = 'PENDING'
  AND t.status = 'ACTIVE'
FOR UPDATE OF u, t SKIP LOCKED;
```

Đây là truy vấn minh họa. Trong transaction ngắn, claim update và tạo lease/attempt; commit trước khi gọi Slack. Không giữ row lock trong suốt request mạng. Sau khi gửi, cập nhật kết quả bằng transaction riêng.

## 18. Chống event trùng bằng idempotency key

Event source có thể gửi lại cùng progress event do retry hoặc consumer restart. `event_key` phải xác định duy nhất một cập nhật nghiệp vụ, ví dụ `RUN-4821:step:validate:completed`.

Khi nhận event:

1. Validate `notification_id`, `event_key` và `sequence`.
2. Insert progress update với trạng thái `PENDING`.
3. Nếu unique constraint báo event đã tồn tại, coi đó là duplicate và không tạo update mới.
4. Worker gửi update đã lưu.
5. Sau response thành công, lưu `message_ts` và trạng thái `SENT`.

Không dùng nội dung text làm idempotency key; hai event khác nhau có thể có cùng nội dung. Không dùng timestamp của event làm key duy nhất nếu nguồn không bảo đảm duy nhất.

## 19. Xử lý timeout và trạng thái `UNKNOWN`

Một tình huống quan trọng:

1. Worker gọi `chat.postMessage` với `thread_ts = root_ts`.
2. Slack tạo reply.
3. Kết nối bị ngắt trước khi ứng dụng nhận response.
4. Database chưa có `message_ts`.

Nếu retry ngay, thread có thể có hai reply giống nhau. Đặt update thành `UNKNOWN` và thực hiện reconciliation trước khi gửi lại.

Có thể đối soát bằng cách gọi `conversations.replies` với `channel` và `ts = root_ts`, sau đó tìm correlation marker của update trong các reply. Cần scope đọc conversation phù hợp, phân trang đầy đủ và xử lý quyền truy cập. Nếu tìm thấy đúng một reply, lưu timestamp của reply đó và chuyển `SENT`. Nếu không tìm thấy hoặc kết quả chưa đủ chắc chắn, giữ `UNKNOWN` và tiếp tục đối soát theo backoff.

Không giả định `event_key` tự được Slack lưu thành metadata. Marker trong text chỉ là một phương tiện correlation có kiểm soát; nó không phải bảo đảm idempotency phía Slack. Nếu nội dung không thể chứa marker, cần một chiến lược reconciliation khác và chấp nhận trường hợp cần xử lý thủ công.

## 20. Xử lý rate limit và retry

Khi Slack trả HTTP 429, đọc `Retry-After` và không gửi lại trước khoảng thời gian đó. Retry cần có giới hạn, backoff và jitter để tránh nhiều worker cùng gửi lại một lúc.

Phân loại lỗi:

| Lỗi | Hành động |
|---|---|
| `missing_scope` | Dừng retry; sửa OAuth scope/installation |
| `not_in_channel` | Dừng retry; kiểm tra bot membership và route |
| `channel_not_found` | Dừng retry; kiểm tra workspace/channel mapping |
| `invalid_blocks` hoặc payload không hợp lệ | Sửa renderer/request trước khi gửi lại |
| HTTP 429 | Chờ `Retry-After`, sau đó retry có giới hạn |
| HTTP 5xx hoặc lỗi kết nối có bằng chứng chưa gửi | Retry theo policy |
| Timeout sau khi request có thể đã tới Slack | `UNKNOWN`, đối soát trước khi retry |

Không retry mọi exception giống nhau. Lỗi xác thực, quyền và payload không tự hết khi chờ. Lỗi timeout có thể mang side effect đã xảy ra; phải phân biệt với lỗi kết nối xảy ra trước khi request được gửi.

## 21. Chính sách broadcast reply

Mặc định dùng `reply_broadcast(false)` để giữ các cập nhật trong thread. Chỉ dùng `true` cho một số mốc mà toàn channel cần nhìn thấy, ví dụ:

- Incident đã được khôi phục.
- Có hành động cần tất cả người theo dõi thực hiện.
- Thông tin kết thúc có ảnh hưởng rộng.

Không broadcast mọi bước nhỏ. Nếu channel nhận quá nhiều reply broadcast, thread không còn giúp giảm nhiễu.

Chính sách broadcast nên nằm trong cấu hình hoặc quyết định nghiệp vụ, không để caller gửi một Boolean tùy ý mà không kiểm tra. Có thể cho phép broadcast chỉ với `update_type = FINAL` và severity phù hợp.

## 22. Có nên cập nhật message gốc không?

Bài lab yêu cầu một message cha và các reply trong thread. Có thể mở rộng bằng `chat.update` để thay đổi phần tóm tắt ở message gốc, ví dụ đổi `Trạng thái: Đang xử lý` thành `Trạng thái: Đã phục hồi`.

Nếu chọn cách này:

- Lưu `root_ts` từ đầu.
- Gọi `chat.update` với `channel` và `ts = root_ts`.
- Không thay đổi root timestamp.
- Vẫn gửi các mốc tiến độ vào thread bằng `thread_ts = root_ts`.
- Serialize update của root để trạng thái cũ không ghi đè trạng thái mới.

Đây là phần mở rộng, không bắt buộc trong bài lab. Không dùng `chat.update` để tạo reply; muốn thêm reply phải gọi `chat.postMessage` với `thread_ts`.

## 23. Kiểm thử gateway và service

Tạo unit test với mock `SlackThreadGateway` để không cần gọi Slack thật. Các test tối thiểu:

1. Start notification gọi `postRoot` đúng một lần.
2. `root_ts` được lưu từ response và thread chuyển `ACTIVE`.
3. Progress update gọi `postReply` với đúng `channel_id`.
4. `thread_ts` truyền vào gateway luôn bằng `root_ts`.
5. Reply trước khi root sẵn sàng bị từ chối hoặc giữ pending.
6. Event có cùng `event_key` không tạo reply thứ hai.
7. Update sequence bị trùng bị từ chối bởi repository/database.
8. Update #3 không được gửi trước update #2.
9. `replyBroadcast` mặc định false.
10. Response API `ok: false` không đánh dấu update `SENT`.
11. Timeout chuyển update sang `UNKNOWN`.
12. Reconciliation tìm được marker thì lưu đúng reply `ts`.
13. Không tìm được marker thì không retry mù.
14. `message_ts` của reply không ghi đè `root_ts`.

## 24. Ví dụ unit test kiểm tra đúng thread

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;

class ProgressNotificationServiceTest {
    @Test
    void sendsEveryUpdateToTheRootThread() throws Exception {
        ProgressRepository repository = Mockito.mock(ProgressRepository.class);
        SlackThreadGateway gateway = Mockito.mock(SlackThreadGateway.class);
        ProgressRenderer renderer = Mockito.mock(ProgressRenderer.class);

        ThreadReference thread = new ThreadReference(
            "notif-1", "C123", "1797150000.000100", "ACTIVE", 0
        );
        when(repository.findByNotificationId("notif-1"))
            .thenReturn(Optional.of(thread));
        ProgressUpdate update = new ProgressUpdate(
            "notif-1", "RUN-4821:step:start", 1,
            "PROGRESS", "Bắt đầu", "Đã bắt đầu kiểm tra"
        );
        when(repository.claimNextPendingUpdate("notif-1"))
            .thenReturn(Optional.of(new StoredProgressUpdate(update, "SENDING")));
        when(renderer.renderUpdate(Mockito.any()))
            .thenReturn("Cập nhật #1 — Đã bắt đầu kiểm tra");
        when(gateway.postReply("C123", "1797150000.000100",
                "Cập nhật #1 — Đã bắt đầu kiểm tra", false))
            .thenReturn(new SlackMessageRef("C123", "1797150100.000200"));

        ProgressNotificationService service = new ProgressNotificationService(
            repository, gateway, renderer
        );
        service.dispatchNextUpdate("notif-1");

        ArgumentCaptor<String> rootTs = ArgumentCaptor.forClass(String.class);
        verify(gateway).postReply(
            Mockito.eq("C123"), rootTs.capture(), Mockito.anyString(), Mockito.eq(false)
        );
        assertEquals("1797150000.000100", rootTs.getValue());
        verify(repository).markUpdateSent("RUN-4821:step:start", "1797150100.000200");
    }
}
```

Các record, repository và renderer trong ví dụ là model của bài lab. Khi ghép vào project, điều chỉnh constructor và package theo codebase. Ý chính của test là xác minh service lấy `root_ts` đã lưu và dùng nó cho reply, sau đó lưu `ts` mới của reply vào update.

## 25. Kiểm thử gateway với Slack response

Ngoài unit test service, kiểm thử adapter SDK hoặc HTTP contract:

| Response/kịch bản | Kết quả mong đợi |
|---|---|
| `ok: true`, có channel và ts | Trả `SlackMessageRef` |
| `ok: false`, `not_in_channel` | Ném lỗi API rejection đã phân loại |
| `ok: false`, `missing_scope` | Không retry tự động |
| HTTP 429 | Lưu `Retry-After`, đưa vào retry scheduler |
| Timeout sau khi gửi | Đánh dấu `UNKNOWN` |
| `ok: true` nhưng thiếu ts | Không giả định thành công hoàn chỉnh; reconciliation |
| Reply request | Có `thread_ts = root_ts` |
| Reply thông thường | `reply_broadcast = false` |

Với Web API, HTTP 200 không đồng nghĩa thao tác thành công. Parse JSON và kiểm tra `ok`. Với Slack Java SDK, kiểm tra `response.isOk()` và các trường cần thiết.

## 26. Kiểm thử tích hợp trong workspace thử nghiệm

Thực hiện một lượt thử thật:

1. Chọn một channel sandbox đã mời bot.
2. Tạo notification ID duy nhất, ví dụ `RUN-LAB-001`.
3. Gọi start và xác nhận chỉ có một root message.
4. Gửi ba progress update với sequence 1, 2, 3.
5. Mở thread và xác nhận cả ba reply nằm dưới root message.
6. Gửi lại event sequence 2 với cùng `event_key`; xác nhận không xuất hiện reply mới.
7. Gửi final update và xác nhận trạng thái notification kết thúc.
8. Kiểm tra database giữ `root_ts` và từng reply `message_ts` riêng.
9. Kiểm tra channel chính không có các reply bị broadcast ngoài dự kiến.

Không chạy test lặp với cùng ID nếu repository không hỗ trợ reset dữ liệu test. Dùng correlation ID mới cho mỗi lượt hoặc dọn dữ liệu sandbox theo quy trình.

## 27. Bài tập mở rộng: cập nhật trạng thái root

Sau khi hoàn thành phần bắt buộc, thêm chức năng cập nhật message gốc:

- Khi bắt đầu: `Đang xử lý`.
- Khi có lỗi: `Đang điều tra` hoặc `Cần hỗ trợ`.
- Khi hoàn tất: `Đã phục hồi` hoặc `Thất bại`.

Dùng `chat.update` với `channel_id` và `root_ts`. Kiểm thử rằng reply vẫn được gửi vào cùng thread sau khi root được cập nhật. Thêm version/sequence để một update cũ không ghi đè trạng thái mới hơn.

## 28. Bài tập mở rộng: Block Kit cho message gốc

Thay root text bằng Block Kit:

- Header hiển thị tên tác vụ hoặc incident.
- Section hiển thị trạng thái và môi trường.
- Fields hiển thị owner, mức độ và thời gian bắt đầu.
- Context hiển thị correlation reference không nhạy cảm.

Giữ fallback `text` có ý nghĩa cho screen reader và preview. Các progress reply có thể vẫn dùng text đơn giản để giảm payload và giữ thread dễ đọc.

## 29. Bài tập mở rộng: phản hồi của người vận hành

Nếu cần nhận phản hồi trong thread, đăng ký Events API hoặc Socket Mode. Khi nhận message event:

1. Xác minh signature nếu dùng HTTP Events API.
2. Deduplicate bằng `event_id`.
3. Kiểm tra `channel` và `thread_ts` khớp `root_ts` của notification.
4. Xác minh user được phép thực hiện hành động.
5. Lưu reply event và cập nhật nghiệp vụ.
6. Nếu cần phản hồi, gửi một reply mới với cùng `thread_ts = root_ts`.

Không coi mọi message trong channel là phản hồi của notification. Chỉ xử lý message thuộc đúng thread và đúng workflow.

## 30. Tiêu chí nghiệm thu

Bài lab được xem là hoàn thành khi:

- [ ] Có một root message cho mỗi notification ID.
- [ ] Root response lưu đúng `channel_id` và `root_ts`.
- [ ] Tất cả progress updates dùng `thread_ts = root_ts`.
- [ ] Mỗi reply lưu `message_ts` riêng.
- [ ] Event trùng không tạo reply trùng trong trường hợp đã được tiếp nhận.
- [ ] Sequence được xử lý theo thứ tự.
- [ ] Reply không broadcast mặc định.
- [ ] API rejection không bị đánh dấu `SENT`.
- [ ] Timeout không rõ kết quả chuyển `UNKNOWN` và có quy trình reconciliation.
- [ ] Token không xuất hiện trong source code hoặc log.
- [ ] Destination được resolve từ cấu hình allowlist.
- [ ] Unit test kiểm tra root/thread routing và idempotency.
- [ ] Integration test xác nhận thread hiển thị đúng trong Slack sandbox.

## 31. Những lỗi thường gặp

- **Gửi mỗi progress update thành message gốc:** channel bị nhiễu và mất mối liên hệ giữa các mốc.
- **Dùng `ts` của reply gần nhất làm `thread_ts`:** reply không còn gắn đúng root thread.
- **Không lưu `root_ts`:** worker không biết nơi gửi update tiếp theo.
- **Ghi đè `root_ts` bằng `message_ts` của reply:** mất định danh thread gốc.
- **Gửi reply trước khi root được xác nhận:** không có timestamp hợp lệ để định tuyến.
- **Không có idempotency key:** event retry tạo reply lặp.
- **Nhiều worker gửi đồng thời:** sequence có thể đảo thứ tự.
- **Retry ngay sau timeout:** có thể tạo reply trùng.
- **Broadcast mọi reply:** channel chính bị spam.
- **Chỉ kiểm tra HTTP 200:** API có thể trả `ok: false` trong JSON.
- **Lưu Slack timestamp dưới dạng số:** có nguy cơ mất độ chính xác.
- **Tin `channel_id` do caller truyền:** có thể gửi sang destination ngoài allowlist.

## 32. Kết quả mong đợi

Sau khi chạy bài lab, channel thử nghiệm có một message gốc cho `RUN-LAB-001`. Mở thread của message đó sẽ thấy các mốc tiếp nhận, kiểm tra, khắc phục và kết quả cuối theo đúng thứ tự. Database giữ một `root_ts` duy nhất cùng các `message_ts` riêng cho từng reply. Gửi lại cùng progress event không làm thread xuất hiện thêm một bản cập nhật trùng.

```mermaid
flowchart TD
    A[Start RUN-LAB-001] --> B[Create one root message]
    B --> C[Save root_ts]
    C --> D[Progress event sequence 1]
    D --> E[Reply with thread_ts = root_ts]
    E --> F[Save reply message_ts]
    F --> G[Progress event sequence 2]
    G --> H[Reply with same root_ts]
    H --> I[Save next reply message_ts]
    I --> J[Final update in same thread]
    J --> K[Mark notification completed]
```

## 33. Tài liệu tham khảo

- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/) — tạo message gốc và reply trong thread.
- [Slack API: Sending and scheduling messages](https://docs.slack.dev/messaging/sending-and-scheduling-messages/) — cách gửi message, reply và broadcast.
- [Slack API: `chat.update`](https://docs.slack.dev/reference/methods/chat.update/) — cập nhật message gốc trong phần mở rộng.
- [Slack API: `conversations.replies`](https://docs.slack.dev/reference/methods/conversations.replies/) — đọc reply để đối soát kết quả chưa xác định.
- [Slack API: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/) — xử lý giới hạn và HTTP 429.
- [Slack Java SDK](https://docs.slack.dev/tools/java-slack-sdk/) — gọi Slack Web API từ Java.
