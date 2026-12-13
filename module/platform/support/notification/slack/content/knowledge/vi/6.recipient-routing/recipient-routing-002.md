# Ánh xạ loại sự kiện, môi trường và mức độ nghiêm trọng sang đích gửi

Trong hệ thống `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring cần chọn đúng nơi nhận cho từng cảnh báo. Một sự kiện thanh toán lỗi ở production có thể cần tới channel của nhóm thanh toán và nhóm trực; một cảnh báo debug ở development chỉ nên tới channel của đội phát triển. Nếu mọi sự kiện đều được gửi vào cùng một channel, người nhận khó phân biệt việc khẩn cấp với thông tin thường ngày và dễ bỏ sót cảnh báo quan trọng.

Định tuyến nên dựa trên ba thuộc tính nghiệp vụ: **loại sự kiện**, **môi trường phát sinh** và **mức độ nghiêm trọng**. Sau đó, chính sách có thể chọn channel, nhóm người nhận, cách nhắc và thread phù hợp. Bài viết này trình bày cách mô hình hóa quy tắc, triển khai bộ chọn đích gửi và kiểm thử để thông báo đến đúng nhóm mà không gây nhiễu.

## 1. Xác định dữ liệu dùng để định tuyến

Trước khi chọn channel, chuẩn hóa thông tin của sự kiện. Một cấu trúc cơ bản có thể gồm:

| Thuộc tính | Ví dụ | Vai trò trong định tuyến |
| --- | --- | --- |
| `eventType` | `payment.failed`, `deployment.completed`, `database.connection_lost` | Xác định nhóm nghiệp vụ hoặc dịch vụ chịu trách nhiệm |
| `environment` | `dev`, `staging`, `prod` | Tách cảnh báo theo môi trường và mức độ ảnh hưởng |
| `severity` | `INFO`, `WARN`, `ERROR`, `CRITICAL` | Xác định độ khẩn cấp, người cần được nhắc và cách hiển thị |
| `service` | `payment-api` | Bổ sung ngữ cảnh để chọn nhóm phụ trách hoặc dashboard |
| `eventId` | `evt-01J...` | Định danh duy nhất để truy vết, chống xử lý trùng và ghi log |
| `incidentKey` | `payment-api:prod:db-timeout` | Gom các sự kiện liên quan vào cùng một sự cố/thread |
| `occurredAt` | Thời điểm phát sinh theo UTC | Sắp xếp sự kiện và tính thời gian xử lý |

Các giá trị này nên được tạo từ nguồn sự kiện đáng tin cậy ở backend. Không suy ra môi trường production từ tên channel hoặc nội dung văn bản do người dùng gửi. Chuẩn hóa `eventType`, `environment` và `severity` thành enum hoặc tập giá trị được kiểm soát để tránh lỗi do khác cách viết như `Production`, `prod` và `PROD`.

Mức độ nghiêm trọng phải có ý nghĩa thống nhất trong toàn hệ thống. Ví dụ:

| Mức | Ý nghĩa | Cách xử lý thường gặp |
| --- | --- | --- |
| `INFO` | Sự kiện thông tin, không cần hành động ngay | Gửi vào channel tổng hợp hoặc ghi nhận theo lô |
| `WARN` | Có dấu hiệu bất thường nhưng dịch vụ vẫn hoạt động | Gửi tới channel nhóm phụ trách, hạn chế mention |
| `ERROR` | Một chức năng hoặc luồng xử lý đang thất bại | Gửi tới channel vận hành của dịch vụ và theo dõi phản hồi |
| `CRITICAL` | Sự cố có tác động nghiêm trọng hoặc cần phản ứng ngay | Gửi tới channel sự cố và nhắc nhóm trực theo chính sách |

Không nên dùng severity làm thước đo duy nhất. Ví dụ, lỗi ở môi trường development thường không cần cùng mức ưu tiên như lỗi tương tự ở production. Quy tắc định tuyến phải xét đồng thời cả môi trường và loại sự kiện.

## 2. Thiết kế ma trận loại sự kiện, môi trường và severity

Ma trận giúp nhóm vận hành thống nhất nơi nhận trước khi viết code. Ví dụ minh họa:

| Loại sự kiện | Môi trường | Severity | Đích gửi | Cách thông báo |
| --- | --- | --- | --- | --- |
| `payment.failed` | `prod` | `ERROR` trở lên | `#payments-alerts` | Thông điệp thông thường, có liên kết tới giao dịch/log đã che dữ liệu nhạy cảm |
| `payment.failed` | `prod` | `CRITICAL` | `#payments-alerts` | Nhắc nhóm trực thanh toán, tạo thread theo incident |
| `deployment.failed` | `prod` | `ERROR` trở lên | `#release-operations` | Kèm phiên bản, pipeline và liên kết rollback |
| `database.connection_lost` | `prod` | `CRITICAL` | `#incident-command` | Nhắc nhóm hạ tầng và nhóm dịch vụ bị ảnh hưởng |
| `deployment.completed` | `staging` | `INFO` | `#staging-releases` | Gửi thông tin gọn, không mention |
| `*` (sự kiện còn lại) | `dev` | `WARN` trở lên | `#dev-alerts` | Gộp hoặc giới hạn tần suất |

Channel trong bảng là tên minh họa. Trong cấu hình production, nên lưu channel ID thay vì phụ thuộc vào tên hiển thị vì channel có thể được đổi tên. Bot cần được thêm vào channel đích; private channel yêu cầu thành viên có quyền phù hợp mời bot vào.

Một số nguyên tắc khi lập ma trận:

- Tách channel production, staging và development để người nhận không nhầm cảnh báo thử nghiệm với sự cố thật.
- Định tuyến theo nhóm sở hữu dịch vụ, không chỉ theo người tạo ra sự kiện.
- Chỉ mention nhóm trực với mức độ và loại sự kiện đã xác định cần phản ứng ngay.
- Có quy tắc mặc định cho sự kiện chưa được khai báo, nhưng không âm thầm chuyển cảnh báo production tới channel development.
- Nếu một sự kiện cần gửi tới nhiều đích, khai báo fan-out tường minh trong cùng chính sách định tuyến và xác định rõ từng đích. Tránh tạo các rule cạnh tranh khiến bộ chọn chỉ lấy một rule hoặc gửi trùng ngoài ý muốn.

## 3. Quy tắc ưu tiên và fallback

Trong thực tế, nhiều rule có thể cùng khớp một sự kiện. Ví dụ, `payment.failed` ở production mức `CRITICAL` có thể khớp rule riêng của thanh toán và rule chung cho mọi sự cố nghiêm trọng. Nếu không có thứ tự ưu tiên, cùng một sự kiện có thể được gửi nhiều lần hoặc tới channel không mong muốn.

Một chính sách dễ vận hành là:

1. Rule đặc thù cho loại sự kiện và môi trường được ưu tiên cao hơn rule tổng quát.
2. Rule severity cao hơn có thể chọn cách nhắc khác. Nếu nghiệp vụ cần fan-out tới nhiều channel, biểu diễn danh sách đích trong một kết quả định tuyến hoặc một cấu hình fan-out riêng.
3. Mỗi rule có `priority` tường minh; không để hai rule cùng mức ưu tiên và cùng điều kiện khớp.
4. Nếu không tìm thấy rule, đưa sự kiện vào trạng thái `UNROUTED` hoặc dead-letter queue, ghi log có cấu trúc và phát tín hiệu vận hành. Với sự kiện critical, cấu hình một fallback channel chuyên dụng đã được phê duyệt.

Không nên coi fallback là lý do để gửi mọi sự kiện không rõ đích vào channel incident. Cách đó tạo nhiễu và làm mất ý nghĩa của cảnh báo khẩn cấp. Nếu không có fallback phù hợp, giữ sự kiện trong hàng đợi lỗi để người vận hành xử lý và sửa cấu hình.

Nên lưu lại quyết định định tuyến: `eventId`, `ruleId`, `channelId`, severity, environment, thời điểm chọn và lý do khớp rule. Dữ liệu này giúp giải thích vì sao cảnh báo được gửi tới một channel cụ thể.

## 4. Biểu diễn rule trong cấu hình Spring

Không nên rải tên channel và điều kiện định tuyến khắp các lớp nghiệp vụ. Đặt rule trong cấu hình tập trung để có thể review, kiểm tra và thay đổi có kiểm soát. Ví dụ `application.yml`:

```yaml
slack:
  routing:
    rules:
      - id: payment-prod-critical
        event-type: payment.failed
        environment: prod
        min-severity: CRITICAL
        priority: 120
        channel-id: C_PAYMENTS_ALERTS
        mention-user-group-id: S_ONCALL_PAYMENTS
        thread-by-incident: true

      - id: payment-prod-error
        event-type: payment.failed
        environment: prod
        min-severity: ERROR
        priority: 100
        channel-id: C_PAYMENTS_ALERTS
        thread-by-incident: true

      - id: all-prod-critical
        event-type: "*"
        environment: prod
        min-severity: CRITICAL
        priority: 90
        channel-id: C_INCIDENT_COMMAND
        mention-user-group-id: S_ONCALL_PLATFORM
        thread-by-incident: true

      - id: dev-warnings
        event-type: "*"
        environment: dev
        min-severity: WARN
        priority: 50
        channel-id: C_DEV_ALERTS
        thread-by-incident: false
```

Các ID bắt đầu bằng `C_` và `S_` ở ví dụ chỉ là placeholder, không phải ID Slack thật. Thay chúng bằng channel ID và user group ID lấy từ workspace tương ứng. Không đưa bot token hoặc Incoming Webhook URL vào file cấu hình được commit; credential phải nằm trong secret manager hoặc biến môi trường được bảo vệ.

Nếu rule thay đổi thường xuyên, có thể lưu trong cơ sở dữ liệu hoặc dịch vụ cấu hình. Dù chọn nơi lưu nào, vẫn cần schema validation, kiểm tra rule trùng, versioning, người thay đổi và khả năng rollback. Không cho phép chỉnh sửa trực tiếp một rule production mà không có review.

## 5. Triển khai bộ chọn đích gửi trong Java

Một resolver nhận sự kiện đã chuẩn hóa và trả về rule phù hợp. Đoạn code dưới đây minh họa cách lọc theo loại sự kiện, môi trường và ngưỡng severity, sau đó chọn rule có priority cao nhất.

```java
enum Severity {
    INFO(0), WARN(1), ERROR(2), CRITICAL(3);

    private final int rank;

    Severity(int rank) {
        this.rank = rank;
    }

    public boolean atLeast(Severity minimum) {
        return this.rank >= minimum.rank;
    }
}

record NotificationEvent(
    String eventId,
    String eventType,
    String environment,
    Severity severity,
    String service,
    String incidentKey
) {}

record SlackRouteRule(
    String id,
    String eventType,
    String environment,
    Severity minSeverity,
    int priority,
    String channelId,
    String mentionUserGroupId,
    boolean threadByIncident
) {
    boolean matches(NotificationEvent event) {
        boolean eventMatches = "*".equals(eventType)
            || eventType.equals(event.eventType());
        boolean environmentMatches = "*".equals(environment)
            || environment.equals(event.environment());

        return eventMatches
            && environmentMatches
            && event.severity().atLeast(minSeverity);
    }
}

final class SlackRouteResolver {
    private final List<SlackRouteRule> rules;

    SlackRouteResolver(List<SlackRouteRule> rules) {
        this.rules = List.copyOf(rules);
    }

    Optional<SlackRouteRule> resolve(NotificationEvent event) {
        return rules.stream()
            .filter(rule -> rule.matches(event))
            .max(Comparator.comparingInt(SlackRouteRule::priority));
    }
}
```

Đây là phần lõi minh họa; trong ứng dụng Spring, có thể bind cấu hình bằng `@ConfigurationProperties` rồi inject danh sách rule vào resolver. Cần kiểm tra cấu hình khi khởi động: channel ID không rỗng, severity hợp lệ, priority không mơ hồ và rule wildcard không vô tình che rule đặc thù. Nếu hai rule cùng priority cùng khớp, nên báo lỗi cấu hình thay vì phụ thuộc thứ tự phần tử trong YAML.

Khi resolver không tìm được rule, service không nên tự chọn một channel bất kỳ:

```java
SlackRouteRule rule = resolver.resolve(event)
    .orElseThrow(() -> new UnroutedNotificationException(event.eventId()));

notificationOutbox.enqueue(event, rule);
```

Trong ví dụ, `notificationOutbox` lưu sự kiện và rule đã chọn trước khi worker gửi tới Slack. Có thể thay bằng cơ chế hàng đợi đang dùng trong hệ thống, nhưng cần giữ được quyết định định tuyến để retry không vô tình chọn một đích khác sau khi cấu hình thay đổi.

## 6. Chọn channel, mention và thread

Sau khi chọn rule, lớp gửi quyết định cách trình bày thông điệp. Dùng `chat.postMessage` khi cần chọn channel động, lấy `channel` và `ts`, hoặc quản lý thread. Incoming Webhook phù hợp với channel cố định; nếu mỗi rule cần đích khác nhau, phải quản lý webhook tương ứng cho từng channel đã cấu hình.

### Mention đúng nhóm

Không tạo mention từ chuỗi tên nhóm tùy ý. Lưu Slack user group ID đã được xác minh và tạo cú pháp mention theo ID, ví dụ `<!subteam^S12345678>`. Chỉ thêm mention khi rule cho phép và severity đạt ngưỡng đã quy định. Với cá nhân, cú pháp là `<@U12345678>`; không dùng email hoặc display name làm định danh mention.

Giới hạn mention giúp tránh đánh thức nhóm trực cho các cảnh báo thông tin. Có thể quy định:

- `INFO`: không mention.
- `WARN`: gửi tới channel nhóm phụ trách, không mention mặc định.
- `ERROR`: mention chỉ khi dịch vụ có SLA yêu cầu phản ứng hoặc cảnh báo kéo dài.
- `CRITICAL`: mention nhóm trực đã cấu hình và cung cấp liên kết runbook.

### Gom sự kiện vào thread

Khi nhiều sự kiện thuộc cùng một incident, tạo một thông điệp gốc trong channel đã chọn và lưu `channelId`, `messageTs` cùng `incidentKey`. Các cập nhật tiếp theo dùng `thread_ts` bằng timestamp của thông điệp gốc để giữ trao đổi trong một thread.

Khóa thread nên đại diện cho một sự cố cụ thể, không chỉ là tên service. Nếu dùng `payment-api` làm khóa duy nhất, mọi sự cố thanh toán trong thời gian dài có thể bị gom vào cùng một thread. Có thể tạo khóa từ service, môi trường và mã incident do hệ thống giám sát hoặc incident manager cấp.

Ví dụ gửi cập nhật trong thread bằng Slack SDK:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(existingThread.channelId())
    .threadTs(existingThread.rootMessageTs())
    .text("Cập nhật: tỷ lệ lỗi đã giảm, nhóm đang tiếp tục theo dõi.")
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Nếu chưa có thread cho incident, gửi thông điệp gốc trước, sau đó lưu timestamp trả về. Khi có nhiều worker xử lý đồng thời, cần khóa hoặc ràng buộc duy nhất theo `incidentKey` để tránh tạo nhiều root message cho cùng một sự cố.

## 7. Kiểm soát nhiễu và bảo đảm cảnh báo có ích

Định tuyến đúng channel chưa đủ nếu một lỗi lặp lại hàng nghìn lần. Kết hợp các cơ chế sau:

- **Deduplication:** tạo fingerprint từ loại sự kiện, service, môi trường và khóa đối tượng bị ảnh hưởng. Trong khoảng thời gian xác định, cập nhật cùng incident thay vì đăng một cảnh báo mới cho mỗi lần retry.
- **Grouping:** gom nhiều lỗi cùng incident vào một thread hoặc một bản tóm tắt theo khoảng thời gian.
- **Rate limiting:** giới hạn số thông điệp theo channel hoặc loại sự kiện. Nếu vượt ngưỡng, gửi bản tổng hợp kèm số lượng và khoảng thời gian.
- **Escalation:** nếu sự cố critical chưa được xác nhận trong thời hạn, chuyển sang nhóm trực hoặc kênh dự phòng theo chính sách đã định nghĩa.
- **Recovery notification:** khi sự cố phục hồi, cập nhật thread hiện có hoặc gửi thông điệp khôi phục có liên kết tới cảnh báo ban đầu.

Không bỏ qua hoàn toàn cảnh báo khi bị giới hạn. Ghi số lượng sự kiện đã gộp, thời điểm đầu/cuối và số lần bị suppress để người vận hành vẫn thấy quy mô vấn đề. Với Slack API, xử lý HTTP 429 theo `Retry-After`; retry có giới hạn, backoff và jitter để không tạo thêm tải.

Nội dung gửi tới Slack nên chứa thông tin đủ để hành động: tên dịch vụ, môi trường, severity, mô tả ngắn, thời điểm, event/incident ID và liên kết tới dashboard hoặc runbook. Không đưa access token, webhook URL, dữ liệu cá nhân hoặc payload giao dịch nhạy cảm vào message. Ưu tiên liên kết tới hệ thống nội bộ có xác thực.

## 8. Ghi nhận và quan sát quyết định định tuyến

Để điều tra khi cảnh báo đến sai nơi hoặc không đến nơi, lưu các trường tối thiểu:

| Trường | Mục đích |
| --- | --- |
| `eventId` và `incidentKey` | Truy vết sự kiện và gom cập nhật |
| `ruleId` cùng phiên bản cấu hình | Biết rule nào đã quyết định đích gửi |
| `environment`, `eventType`, `severity` | Giải thích điều kiện khớp |
| `channelId` và `messageTs` | Định danh thông điệp Slack đã tạo |
| `attemptCount`, `lastError`, `nextAttemptAt` | Theo dõi retry và lỗi gửi |
| `routingStatus`, `deliveryStatus` | Phân biệt chưa định tuyến, đang gửi, Slack chấp nhận hoặc thất bại |

Không gộp `routingStatus` với `deliveryStatus`. Một sự kiện có thể đã chọn được channel nhưng chưa gửi thành công; ngược lại, một request được Slack chấp nhận cũng chưa chứng minh người nhận đã đọc hay xử lý. Ghi log theo event ID và rule ID, nhưng loại bỏ token, webhook URL và nội dung nhạy cảm.

Các chỉ số hữu ích gồm số sự kiện không có rule, số thông điệp theo channel/severity/environment, tỷ lệ bị gộp, số lần HTTP 429, thời gian từ phát sinh đến Slack chấp nhận và thời gian từ cảnh báo tới xác nhận của người trực. Nếu một channel nhận quá nhiều `INFO` trong khi `CRITICAL` ít được phản hồi, cần xem lại ma trận và ngưỡng mention.

## 9. Kiểm thử chính sách định tuyến

Kiểm thử resolver độc lập với Slack trước, sau đó kiểm thử tích hợp việc gửi. Một bộ test cần bao phủ cả rule đặc thù, rule wildcard, severity ngưỡng và trường hợp không có đích.

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| `payment.failed`, `prod`, `CRITICAL` | Chọn rule critical của payment theo priority cao nhất |
| `payment.failed`, `prod`, `ERROR` | Chọn rule payment production phù hợp |
| `deployment.completed`, `staging`, `INFO` | Chọn channel staging, không gửi vào channel production |
| Sự kiện `WARN` ở `dev` | Chọn rule development tổng quát |
| Sự kiện production không có rule và không có fallback | Đánh dấu `UNROUTED` hoặc đưa vào dead-letter queue; không gửi ngẫu nhiên |
| Hai rule cùng priority cùng khớp | Từ chối cấu hình hoặc báo lỗi rõ ràng |
| Hai worker xử lý cùng `incidentKey` | Chỉ tạo một root message; worker còn lại cập nhật thread đó |
| Cùng một event được phát lại | Không tạo thông điệp trùng ngoài chính sách deduplication |
| Severity thấp lặp lại vượt ngưỡng | Gửi bản tổng hợp và ghi nhận số lượng bị gộp |
| Channel ID không hợp lệ hoặc bot chưa tham gia | Ghi lỗi định tuyến/gửi, không đánh dấu Slack đã chấp nhận |

Trong kiểm thử tích hợp, dùng workspace và channel thử nghiệm. Kiểm tra payload thực tế, channel ID, mention, Block Kit và `thread_ts`. Mô phỏng HTTP 429, timeout và lỗi quyền để xác minh hàng đợi, retry và trạng thái không bị cập nhật sai. Không dùng channel production để thử rule mới.

## 10. Nguyên tắc vận hành

- Chuẩn hóa event type, environment và severity trước khi định tuyến.
- Duy trì ma trận rule có chủ sở hữu, priority, version và fallback được phê duyệt.
- Dùng channel ID và user group ID đã xác minh; mời bot vào channel đích.
- Tách channel theo môi trường và nhóm chịu trách nhiệm; chỉ mention khi severity và chính sách yêu cầu.
- Lưu `channelId` và `messageTs` để cập nhật thread theo incident, đồng thời chống tạo root message trùng.
- Gộp, deduplicate và điều tiết sự kiện lặp; tôn trọng rate limit của Slack.
- Lưu lại rule đã chọn và trạng thái gửi để có thể giải thích, theo dõi và khôi phục.

Với chính sách định tuyến rõ ràng, ứng dụng Java/Spring có thể biến mỗi sự kiện thành một thông báo có đúng người phụ trách, đúng channel hoặc thread và đúng mức độ chú ý. Điều này giúp nhóm vận hành phản ứng nhanh với sự cố quan trọng trong khi vẫn giữ các channel Slack đủ yên tĩnh để theo dõi lâu dài.
