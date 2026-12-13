# Tách mô hình thông báo nghiệp vụ khỏi payload riêng của Slack

## 1. Vì sao không nên để nghiệp vụ tạo trực tiếp Slack payload?

Một service nghiệp vụ thường biết điều gì vừa xảy ra: báo cáo xuất thất bại, giao dịch cần đối soát, hàng đợi xử lý bị tắc hoặc một yêu cầu hỗ trợ sắp vượt SLA. Nó không nên phải biết Slack cần trường `channel`, `text`, `blocks`, `thread_ts` hay cấu trúc JSON nào để hiển thị sự kiện đó.

Nếu mỗi service tự tạo payload Slack, định dạng và quy tắc gửi sẽ bị lặp ở nhiều nơi. Một service dùng `mrkdwn`, service khác tự ghép mention, service thứ ba hard-code channel ID. Khi đổi bố cục Block Kit, thêm Incoming Webhooks, chuyển sang Web API hoặc thay quy tắc định tuyến, nhóm phát triển phải sửa nhiều luồng nghiệp vụ. Các service cũng dễ phụ thuộc vào thư viện Slack SDK và khó kiểm thử khi không có Slack.

Giải pháp là tách **ý nghĩa của thông báo** khỏi **cách một nhà cung cấp trình bày và vận chuyển thông báo**. Lớp nghiệp vụ tạo một mô hình thông báo trung lập, có tiêu đề, nội dung, mức độ, người nhận logic và dữ liệu cần thiết. Một adapter ở lớp hạ tầng chuyển mô hình đó thành payload Slack, chọn channel hoặc thread, gọi Slack API và xử lý response.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring dùng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để gửi cảnh báo đúng người nhận. Việc phân tách này giúp logic nghiệp vụ không phụ thuộc vào Slack, đồng thời cho phép kiểm soát token, rate limit, retry, lỗi gửi và kiểm thử ở đúng lớp.

## 2. Ranh giới trách nhiệm của các lớp

Một kiến trúc có thể chia thành bốn phần:

1. **Domain:** mô tả sự kiện và quy tắc nghiệp vụ. Domain không biết Slack, channel ID, Block Kit hoặc token.
2. **Application:** quyết định sự kiện nào cần thông báo, tạo mô hình thông báo trung lập, ghi Outbox và điều phối việc gửi.
3. **Port:** định nghĩa hợp đồng mà application cần, ví dụ `NotificationSender`. Hợp đồng chỉ dùng kiểu dữ liệu của ứng dụng.
4. **Infrastructure adapter:** triển khai port bằng Slack. Adapter định tuyến người nhận, lấy credential, render thành `text`/`blocks`, gọi Web API hoặc webhook và chuyển kết quả thành trạng thái nội bộ.

```mermaid
flowchart TD
    D[Domain event] --> A[Application notification composer]
    A --> O[Outbox / durable queue]
    O --> P[NotificationSender port]
    P --> S[Slack sender adapter]
    S --> R[Resolve tenant, installation and destination]
    R --> V[Slack message renderer]
    V --> T[Slack transport: Web API or Incoming Webhook]
    T --> L[Delivery result and metrics]
    L --> O
```

Domain phát ra sự kiện như `ReportExportFailed`. Application hiểu rằng sự kiện này cần thông báo cho nhóm vận hành báo cáo và tạo một `Notification`. Adapter Slack mới biết `recipientKey=report-operations` được ánh xạ tới channel ID nào, bot token nào được dùng và Block Kit cần render ra sao.

Điều quan trọng là hướng phụ thuộc: domain và application phụ thuộc vào mô hình của chính ứng dụng; Slack adapter phụ thuộc vào application port và Slack SDK. Không để domain import `com.slack.api.*` hoặc giữ đối tượng `ChatPostMessageRequest`.

## 3. Phân biệt domain event với notification model

Domain event ghi nhận một điều đã xảy ra trong nghiệp vụ. Nó có thể được nhiều thành phần sử dụng: cập nhật trạng thái, audit, analytics hoặc thông báo. Notification model là yêu cầu truyền đạt một phần thông tin của sự kiện tới một nhóm người nhận.

Ví dụ domain event:

```java
public record ReportExportFailed(
    String tenantId,
    String exportId,
    int processedCount,
    int totalCount,
    Instant occurredAt,
    String correlationId
) {}
```

Event này không chứa `channelId`, Slack `userId`, `mrkdwn` hoặc Block Kit. Nó mô tả việc xuất báo cáo thất bại và dữ liệu nghiệp vụ cần thiết để xử lý.

Application chuyển event thành notification intent:

```java
public record Notification(
    String notificationId,
    String tenantId,
    String recipientKey,
    NotificationSeverity severity,
    String title,
    String summary,
    Instant occurredAt,
    List<NotificationField> fields,
    List<NotificationLink> links,
    String correlationId
) {}

public enum NotificationSeverity {
    INFO, WARNING, ERROR, CRITICAL
}

public record NotificationField(String label, String value) {}

public record NotificationLink(String label, URI uri) {}
```

Đây là mô hình ví dụ ở cấp application. Nó chứa dữ liệu trung lập để diễn đạt thông báo, không chứa cấu trúc riêng của Slack. `recipientKey` là khóa logic do ứng dụng định nghĩa, không phải channel ID. `NotificationLink` là liên kết tới trang nghiệp vụ có xác thực; adapter quyết định hiển thị thành link trong `mrkdwn` hay button trong Block Kit.

Không nên đưa toàn bộ domain entity vào notification. Hãy chọn các trường tối thiểu mà người nhận cần biết. Việc gửi một object JPA đầy đủ có thể làm lộ dữ liệu, tạo phụ thuộc vào persistence model và khiến payload thay đổi ngoài ý muốn khi entity được mở rộng.

## 4. Tạo notification ở application service

Application service nhận event hoặc kết quả use case, áp dụng chính sách và tạo notification. Nó quyết định **có gửi hay không**, **gửi cho nhóm logic nào** và **nội dung nghiệp vụ nào cần truyền đạt**. Nó không quyết định Slack channel ID hoặc cách viết JSON blocks.

Ví dụ:

```java
@Service
public class ReportNotificationHandler {
    private final NotificationOutbox outbox;

    public ReportNotificationHandler(NotificationOutbox outbox) {
        this.outbox = outbox;
    }

    public void on(ReportExportFailed event) {
        Notification notification = new Notification(
            "report-failed-" + event.exportId(),
            event.tenantId(),
            "report-operations",
            NotificationSeverity.ERROR,
            "Tác vụ xuất báo cáo thất bại",
            "Đã xử lý " + event.processedCount() + " trên "
                + event.totalCount() + " bản ghi.",
            event.occurredAt(),
            List.of(
                new NotificationField("Mã tác vụ", event.exportId()),
                new NotificationField("Đã xử lý", event.processedCount()
                    + "/" + event.totalCount())
            ),
            List.of(new NotificationLink(
                "Mở chi tiết",
                URI.create("https://internal.example/exports/" + event.exportId())
            )),
            event.correlationId()
        );

        outbox.append(notification);
    }
}
```

Ví dụ dùng `NotificationOutbox` để ghi yêu cầu gửi bền vững. Trong ứng dụng thực tế, URL chi tiết cần được tạo bằng link builder đáng tin cậy, có kiểm tra tenant và quyền truy cập; không ghép dữ liệu đầu vào không tin cậy thành URL tùy ý.

Application service cũng là nơi áp dụng chính sách thông báo: severity nào cần gửi, có gộp sự kiện trùng không, có cần mention nhóm trực hay chỉ đăng vào channel, và nội dung nào được phép chia sẻ. Những quyết định này dựa trên ý nghĩa nghiệp vụ và chính sách ứng dụng, không dựa trên cú pháp Slack.

## 5. Định nghĩa port gửi thông báo trung lập

Port là hợp đồng giữa application và hạ tầng gửi. Hợp đồng không nên yêu cầu caller truyền `ChatPostMessageRequest`, `LayoutBlock`, Slack token hoặc webhook URL.

Ví dụ một port đơn giản:

```java
public interface NotificationSender {
    DeliveryResult send(Notification notification);
}

public record DeliveryResult(
    String notificationId,
    DeliveryStatus status,
    String providerReference,
    String errorCode
) {}

public enum DeliveryStatus {
    SENT, RETRYABLE_FAILURE, PERMANENT_FAILURE
}
```

`providerReference` là tham chiếu kỹ thuật tùy adapter, chẳng hạn message timestamp đã được lưu dưới dạng chuỗi. Nếu muốn application hoàn toàn không cần biết tham chiếu của nhà cung cấp, có thể thay bằng một delivery ID nội bộ và để adapter lưu mapping. Tránh đặt tên trường chung như `ts` hoặc `thread_ts` trong mô hình nghiệp vụ.

Port có thể là đồng bộ hoặc bất đồng bộ tùy hệ thống. Với luồng cần độ tin cậy cao, thường nên để worker đọc Outbox rồi gọi sender; trạng thái gửi được cập nhật riêng. Không nên giữ một transaction database mở trong lúc chờ Slack response.

## 6. Slack adapter chịu trách nhiệm chuyển đổi

Slack adapter là nơi duy nhất cần biết cấu trúc riêng của Slack. Adapter nhận `Notification`, sau đó:

1. Xác định tenant và Slack installation tương ứng.
2. Kiểm tra installation còn hoạt động và credential thuộc workspace dự kiến.
3. Ánh xạ `recipientKey` tới destination đã được phê duyệt.
4. Chọn bot token hoặc webhook URL từ secret manager.
5. Render `Notification` thành Slack `text`, `blocks`, mention hoặc link.
6. Gửi bằng Web API/Slack SDK hoặc Incoming Webhooks.
7. Kiểm tra response, lưu tham chiếu message và chuyển lỗi thành kết quả delivery nội bộ.

Các lớp bên trong adapter có thể được tách tiếp:

| Thành phần | Trách nhiệm |
| --- | --- |
| `SlackInstallationResolver` | Tìm installation và credential theo tenant/workspace. |
| `SlackDestinationResolver` | Ánh xạ `recipientKey` tới channel hoặc thread phù hợp. |
| `SlackMessageRenderer` | Chuyển mô hình trung lập thành `text` và Block Kit. |
| `SlackTransport` | Gọi Web API hoặc Incoming Webhook. |
| `SlackDeliveryMapper` | Chuyển response/error Slack thành trạng thái delivery nội bộ. |

Các thành phần này có thể là class riêng hoặc module con tùy quy mô. Mục tiêu là giữ một ranh giới rõ ràng: chỉ adapter hiểu Slack-specific payload và API.

## 7. Renderer chuyển nội dung trung lập thành Block Kit

Renderer nhận các trường đã chuẩn hóa và quyết định bố cục. Ví dụ `NotificationField` có thể trở thành `section.fields`, `NotificationLink` có thể thành link trong `mrkdwn` hoặc button accessory, còn severity được hiển thị bằng nhãn chữ.

Ví dụ phác thảo renderer:

```java
public SlackMessage render(Notification notification) {
    String fallback = "[" + notification.severity() + "] "
        + notification.title() + ": " + notification.summary();

    List<LayoutBlock> blocks = new ArrayList<>();
    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(notification.title())
            .build())
        .fields(notification.fields().stream()
            .map(field -> MarkdownTextObject.builder()
                .text("*" + escape(field.label()) + "*\n" + escape(field.value()))
                .build())
            .toList())
        .build());

    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(notification.summary())
            .build())
        .build());

    return new SlackMessage(fallback, blocks);
}
```

Đây là ví dụ kiến trúc; cần kiểm tra builder và kiểu block theo phiên bản Slack SDK đang dùng. Trong renderer thực tế, phải giới hạn số lượng/độ dài fields, xử lý trường rỗng, kiểm tra URL và escape dữ liệu trước khi chèn vào `mrkdwn`. Có thể dùng `plain_text` cho dữ liệu không cần định dạng để tránh mention hoặc markup ngoài ý muốn.

Fallback `text` cần diễn đạt đủ ý nghĩa khi blocks không hiển thị hoặc được đọc bằng công nghệ hỗ trợ truy cập. Không để toàn bộ nội dung quan trọng chỉ nằm trong một button hoặc một trường trực quan.

## 8. Chọn Incoming Webhooks hay Web API ở adapter

Mô hình `Notification` không cần biết phương thức vận chuyển. Adapter có thể chọn transport theo cấu hình và khả năng cần thiết:

| Nhu cầu | Transport phù hợp | Ghi chú |
| --- | --- | --- |
| Đăng một message tới channel đã gắn cố định với webhook | Incoming Webhooks | Router chọn đúng webhook URL cho destination. |
| Chọn channel theo `recipientKey` và channel ID | Slack Web API `chat.postMessage` | Dùng bot token của installation và kiểm tra quyền channel. |
| Gửi vào thread, cập nhật message hoặc dùng các thao tác hội thoại khác | Slack Web API | Cần lưu `channel` và timestamp phù hợp. |
| Dùng Block Kit | Cả hai cơ chế gửi message đều có thể truyền nội dung blocks theo hỗ trợ của Slack | Renderer tạo payload; transport chỉ vận chuyển. |

Không để application service quyết định `chat.postMessage` hay webhook bằng cách kiểm tra tên channel. Cấu hình transport thuộc adapter hoặc cấu hình installation. Nếu một destination chỉ hỗ trợ webhook cố định, adapter có thể chọn webhook; nếu cần thao tác thread hoặc quản lý message, dùng Web API.

## 9. Định tuyến và bảo vệ ranh giới tenant

`recipientKey` là khóa logic, ví dụ `report-operations` hoặc `platform-oncall`. Adapter ánh xạ khóa này theo tenant và installation. Không nhận channel ID hoặc webhook URL tùy ý từ request bên ngoài.

Một mô hình định tuyến:

```text
tenantId
  -> active Slack installation
      -> verified workspace/team ID
          -> recipientKey
              -> approved destination
                  -> channel ID or webhook secret reference
```

Trước khi gửi, kiểm tra:

- `tenantId` lấy từ ngữ cảnh server đã xác thực và gắn với notification.
- Installation đang hoạt động và thuộc tenant đó.
- Token đã được xác minh với workspace mong đợi; webhook secret thuộc đúng installation và destination.
- Destination được bật và cho phép loại sự kiện/phân loại dữ liệu đó.
- Bot có quyền truy cập channel; nếu là private channel, membership phải phù hợp.
- Nội dung không chứa dữ liệu vượt quá quyền người nhận.

Nếu mapping thiếu hoặc không khớp, trả lỗi định tuyến có thể điều tra. Không fallback sang channel chung của toàn hệ thống vì điều đó có thể làm lộ dữ liệu giữa tenant.

## 10. Quản lý retry, rate limit và delivery state

Adapter không nên biến mọi lỗi Slack thành cùng một lỗi chung. Hãy phân loại response và chuyển thành trạng thái nội bộ:

| Tình huống Slack | Phân loại nội bộ | Hướng xử lý |
| --- | --- | --- |
| Gửi thành công và có message reference | `SENT` | Lưu delivery reference và thời điểm gửi. |
| HTTP 429 với `Retry-After` | `RETRYABLE_FAILURE` | Chờ theo header, backoff và giới hạn số lần thử. |
| Lỗi mạng/timeout | `RETRYABLE_FAILURE` hoặc kết quả chưa rõ | Đối soát trước khi gửi lại để tránh message trùng. |
| `invalid_auth`, `missing_scope`, `not_in_channel` | `PERMANENT_FAILURE` cho cấu hình hiện tại | Sửa credential/quyền rồi mới phát lại. |
| Payload không hợp lệ | `PERMANENT_FAILURE` | Sửa renderer hoặc dữ liệu; không retry payload cũ. |

Với `AsyncMethodsClient`, Slack Java SDK có hàng chờ và cơ chế điều tiết request. Queue này không thay thế Outbox bền vững. Application nên lưu notification trước khi gửi để khi process dừng vẫn có thể tiếp tục. Worker cập nhật trạng thái delivery khi Slack adapter trả kết quả.

Timeout có thể xảy ra sau khi Slack đã nhận message nhưng ứng dụng chưa nhận response. Lưu `notificationId` làm khóa truy vết, giữ trạng thái `UNKNOWN` nếu chưa biết kết quả và có chính sách đối soát. Không mặc định retry một `chat.postMessage` sau timeout là an toàn vì có thể tạo message trùng.

## 11. Phiên bản hóa mô hình và thay đổi payload

Mô hình trung lập cũng cần được quản lý phiên bản. Nếu Outbox giữ notification trong thời gian dài, worker có thể đọc một bản ghi được tạo bởi phiên bản ứng dụng cũ. Thay đổi tên trường hoặc ý nghĩa của `severity` có thể làm worker mới không xử lý được dữ liệu cũ.

Có thể thêm `schemaVersion` vào envelope lưu trữ:

```java
public record NotificationEnvelope(
    int schemaVersion,
    Notification notification,
    Instant createdAt
) {}
```

Khi thay đổi schema:

- Ưu tiên thay đổi tương thích ngược, ví dụ thêm trường tùy chọn.
- Định nghĩa giá trị mặc định khi đọc bản ghi cũ.
- Không đổi ý nghĩa của một severity hoặc recipient key mà không có kế hoạch chuyển đổi.
- Nếu payload đã được lưu lâu dài, giữ mapper từ version cũ sang model hiện tại.
- Không lưu Slack `blocks` đã render làm nguồn dữ liệu chính; render lại từ mô hình trung lập khi cần gửi lại, trừ khi yêu cầu kiểm toán cần lưu snapshot riêng.

Slack payload có thể thay đổi theo thiết kế giao diện mà không cần thay đổi schema nghiệp vụ. Đây là một lợi ích chính của việc tách hai mô hình.

## 12. Kiểm thử từng lớp độc lập

Việc tách mô hình giúp kiểm thử nhanh mà không cần workspace Slack thật.

**Domain/application tests:** kiểm tra sự kiện nào tạo notification, severity, recipient key và nội dung có đúng không; kiểm tra quy tắc không gửi khi sự kiện không thuộc phạm vi thông báo.

**Renderer tests:** cung cấp một `Notification` cố định và kiểm tra fallback text, blocks, fields, link, escaping, giới hạn payload và dữ liệu nhạy cảm. Renderer test không cần token hoặc gọi mạng.

**Routing tests:** kiểm tra `tenantId` và `recipientKey` ánh xạ tới đúng installation/destination; từ chối workspace mismatch, installation bị thu hồi và recipient key không tồn tại.

**Transport tests:** mock Slack SDK hoặc HTTP client để mô phỏng success, `ok: false`, 429, timeout và lỗi kết nối. Kiểm tra adapter chuyển lỗi sang trạng thái nội bộ đúng.

**Integration tests:** dùng workspace và channel thử nghiệm với secret riêng để xác nhận quyền, payload và hiển thị thực tế. Không dùng token production trong CI.

Ví dụ unit test cho application handler:

```java
@Test
void failedExportCreatesBusinessNotification() {
    ReportExportFailed event = new ReportExportFailed(
        "tenant-42", "EXP-8241", 8200, 10000,
        Instant.parse("2026-12-13T09:15:00Z"), "corr-a18d2c"
    );

    handler.on(event);

    ArgumentCaptor<Notification> captor =
        ArgumentCaptor.forClass(Notification.class);
    verify(outbox).append(captor.capture());

    Notification notification = captor.getValue();
    assertEquals("tenant-42", notification.tenantId());
    assertEquals("report-operations", notification.recipientKey());
    assertEquals(NotificationSeverity.ERROR, notification.severity());
    assertTrue(notification.summary().contains("8.200"));
}
```

Test này xác minh ý nghĩa nghiệp vụ của notification mà không cần biết Slack dùng `section.fields` hay message text. Một test renderer riêng sẽ kiểm tra cách notification đó được chuyển thành Block Kit.

## 13. Những dấu hiệu cho thấy ranh giới đang bị phá vỡ

Hãy xem lại kiến trúc nếu gặp một trong các dấu hiệu sau:

- Domain hoặc application import `com.slack.api.*`.
- Service nghiệp vụ lưu `channelId`, webhook URL hoặc bot token.
- Event nghiệp vụ có trường `blocks`, `mrkdwn`, `thread_ts` hoặc `action_id`.
- Nhiều service tự ghép cú pháp mention hoặc JSON Slack.
- Unit test nghiệp vụ cần mock `MethodsClient` hoặc tạo Slack request object.
- Thay đổi bố cục message buộc phải sửa logic xử lý đơn hàng/tác vụ.
- Retry Slack được thực hiện trực tiếp trong transaction nghiệp vụ.
- Một lỗi định tuyến khiến ứng dụng gửi vào channel mặc định ngoài tenant.

Các dấu hiệu này cho thấy logic trình bày, vận chuyển hoặc credential đã rò rỉ qua ranh giới. Hãy chuyển trách nhiệm đó về adapter và giữ hợp đồng application trung lập.

## 14. Checklist thiết kế sender architecture

- [ ] Domain event chỉ mô tả điều đã xảy ra, không chứa Slack-specific fields.
- [ ] Application tạo notification model trung lập với severity, nội dung và recipient key logic.
- [ ] Không truyền channel ID, webhook URL, token, `blocks` hoặc `thread_ts` vào domain/application.
- [ ] Notification sender port chỉ dùng kiểu dữ liệu nội bộ của ứng dụng.
- [ ] Slack adapter chịu trách nhiệm installation, routing, rendering và transport.
- [ ] Renderer có fallback text, escape nội dung và kiểm tra giới hạn Block Kit.
- [ ] Transport phân biệt Incoming Webhooks với Web API theo khả năng và cấu hình.
- [ ] Tenant/workspace/destination được kiểm tra trước khi gửi.
- [ ] Outbox hoặc queue bền vững lưu notification trước khi gọi Slack.
- [ ] Retry phân loại 429, lỗi tạm thời, lỗi cấu hình và timeout chưa rõ kết quả.
- [ ] Delivery state lưu notification ID, installation, destination và trạng thái mà không lưu secret.
- [ ] Unit test domain, application, renderer, routing và transport độc lập.

## 15. Nguyên tắc cần ghi nhớ

Domain mô tả sự kiện; application quyết định sự kiện nào cần thông báo và tạo một notification trung lập; port định nghĩa hợp đồng gửi; Slack adapter chuyển notification thành channel, `text`, Block Kit và request Web API hoặc Incoming Webhook. Chỉ adapter mới cần biết Slack SDK, token, webhook URL, `channel_id`, `thread_ts` và cấu trúc payload.

Hãy giữ `recipientKey` ở mô hình application, để adapter ánh xạ nó theo tenant và installation. Ghi notification vào Outbox nếu cần độ bền, kiểm tra workspace và quyền trước khi gửi, phân loại lỗi và lưu delivery state. Khi đó, thay đổi giao diện Slack hoặc cơ chế vận chuyển không buộc phải thay đổi nghiệp vụ; hệ thống Java/Spring cũng dễ kiểm thử, bảo trì và mở rộng hơn.
