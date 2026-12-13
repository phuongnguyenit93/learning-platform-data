# Cảnh báo khi Slack lỗi mà không phụ thuộc duy nhất vào chính kênh Slack

Một hệ thống thông báo không thể chỉ dùng Slack để báo rằng Slack đang gặp sự cố. Nếu Slack API bị gián đoạn, bot token bị thu hồi, webhook bị vô hiệu hóa hoặc sender không thể kết nối tới Slack, cảnh báo lỗi gửi Slack cũng có thể bị kẹt trong chính queue Slack. Đội vận hành khi đó không biết hệ thống đang mất khả năng thông báo.

Giải pháp là xây dựng một đường cảnh báo độc lập (out-of-band). Ứng dụng vẫn dùng Slack cho thông báo thường ngày, nhưng các tín hiệu về lỗi tích hợp, backlog, mất khả năng gửi hoặc mất telemetry phải có thể đi qua một kênh khác như hệ thống on-call, email, SMS, voice hoặc nền tảng incident management. Đường dự phòng cần có credential, hạ tầng và cơ chế kiểm tra riêng để không phụ thuộc cùng một điểm lỗi với Slack.

    flowchart TD
        A[Slack notification service] --> B[Metrics / logs / traces]
        B --> C[Independent monitoring]
        C --> D{Slack delivery healthy?}
        D -->|Yes| E[Normal alerts to Slack]
        D -->|No| F[Out-of-band alert policy]
        F --> G[Pager / incident platform]
        F --> H[Email / SMS / voice]
        F --> I[Operations dashboard]
        E --> J[Slack API / Webhook]
        J --> K[Delivery result]
        K --> B
        G --> L[On-call response]
        H --> L
        I --> L

## 1. Vì sao không thể dùng Slack để cảnh báo Slack bị lỗi?

Đây là một dạng phụ thuộc vòng tròn. Nếu thành phần gửi Slack là thành phần duy nhất phát cảnh báo, lỗi ở chính thành phần đó có thể làm mất cả thông báo về lỗi. Ví dụ:

- Slack Web API trả HTTP 429 liên tục; worker trì hoãn mọi delivery nhưng cảnh báo rate limit cũng nằm trong cùng queue.
- Bot token bị revoke; mọi chat.postMessage thất bại, kể cả message “Slack integration is down”.
- Incoming Webhook URL bị xóa; sender không thể gửi thông báo tới channel để báo webhook đã hỏng.
- DNS, proxy hoặc egress network của ứng dụng gặp lỗi; ứng dụng không thể kết nối Slack nhưng vẫn có thể ghi metric nội bộ.
- Queue notification bị đầy hoặc worker pool bị treo; chính pipeline Slack không còn khả năng xử lý alert mới.
- Hệ thống telemetry bị mất dữ liệu; không có metric mới để kích hoạt cảnh báo nếu chỉ dựa trên điều kiện lỗi gửi.

Không cần bỏ Slack khỏi hệ thống cảnh báo. Slack vẫn là kênh hữu ích cho thông báo vận hành thông thường. Điều cần thiết là có một kênh khác đủ độc lập để báo khi Slack hoặc đường gửi Slack không còn đáng tin cậy.

## 2. Thiết kế hai đường thông báo có phạm vi rõ ràng

Tách thông báo nghiệp vụ khỏi cảnh báo sức khỏe của notification platform:

| Đường | Nội dung | Kênh chính | Khi kênh chính lỗi |
|---|---|---|---|
| Business notification | Payment failed, deployment, trạng thái job, sự kiện sản phẩm | Slack | Theo policy nghiệp vụ: retry, digest, queue hoặc recipient fallback đã phê duyệt |
| Platform/operations alert | Slack API lỗi, worker chết, queue backlog, token revoked, mất telemetry | On-call/incident platform độc lập | Có thể thêm email/SMS/voice hoặc escalation khác |

Đường operations alert nên được vận hành bởi hệ thống giám sát có thể quan sát notification service từ bên ngoài. Không để mọi tín hiệu sức khỏe chỉ được tính và gửi bên trong cùng process đang gặp lỗi.

Một thiết kế thường dùng là:

- Notification service xuất metrics, logs và traces.
- Prometheus, OpenTelemetry Collector hoặc nền tảng monitoring thu thập dữ liệu độc lập.
- Alert evaluator phát hiện điều kiện lỗi.
- Alertmanager hoặc incident platform gửi cảnh báo qua integration không phụ thuộc Slack.
- On-call nhận cảnh báo và truy cập dashboard/log để điều tra.

Có thể gửi bản sao cảnh báo sang Slack khi Slack hoạt động, nhưng bản gửi Slack chỉ là bản bổ sung. Trạng thái cảnh báo và lịch sử xử lý phải được giữ ở hệ thống monitoring/incident platform.

## 3. Chọn kênh dự phòng thực sự độc lập

Một kênh dự phòng chỉ có ích nếu nó không chia sẻ cùng nguyên nhân lỗi với Slack. Đánh giá theo provider, credential, network path, runtime và người nhận.

| Kênh dự phòng | Điểm mạnh | Phụ thuộc cần kiểm tra |
|---|---|---|
| Incident/on-call platform | Có escalation, acknowledgment, lịch trực và audit | Integration token, provider, routing và mạng egress |
| Email | Phù hợp cảnh báo có ngữ cảnh và liên kết điều tra | SMTP/API provider, domain, spam filtering và mailbox availability |
| SMS | Có thể tới người trực khi ứng dụng chat không hoạt động | Nhà cung cấp SMS, số điện thoại, quốc gia và chi phí |
| Voice call | Hữu ích cho incident nghiêm trọng cần escalation | Telephony provider, danh sách số và quy trình xác nhận |
| Monitoring dashboard | Cho biết trạng thái, backlog và lịch sử | Người vận hành phải chủ động truy cập; không thay thế paging |
| Kênh chat khác | Dễ trao đổi nếu provider độc lập | Không dùng cùng workspace, token, egress hoặc identity provider nếu muốn giảm lỗi chung |

Không mặc định email luôn độc lập. Nếu cả Slack và email cùng phụ thuộc một DNS resolver hoặc egress gateway đang lỗi, cả hai có thể mất kết nối. Nếu SMS và voice cùng dùng một nhà cung cấp, chúng cũng có thể cùng gián đoạn. Với hệ thống quan trọng, chọn provider và đường truyền có mức độc lập phù hợp với yêu cầu vận hành.

## 4. Những tín hiệu cần theo dõi

Không chỉ cảnh báo khi có exception. Một số lỗi biểu hiện bằng việc throughput giảm, backlog tăng hoặc telemetry ngừng cập nhật.

| Nhóm | Tín hiệu | Điều có thể xảy ra |
|---|---|---|
| Slack API | HTTP 5xx, timeout, lỗi kết nối, lỗi DNS | Slack hoặc đường mạng tới Slack không sẵn sàng |
| Rate limit | HTTP 429, cooldown duration, retry tăng | Sender vượt giới hạn hoặc traffic tăng đột biến |
| Authentication | invalid_auth, token_revoked, missing_scope | Token hoặc quyền installation không hợp lệ |
| Destination | channel_not_found, not_in_channel, webhook invalid | Cấu hình channel hoặc membership sai |
| Worker | Consumer lag, worker heartbeat mất, executor saturation | Delivery không được xử lý |
| Queue | Depth, oldest age, outbox lag, DLQ growth | Hệ thống không theo kịp tốc độ phát sinh |
| Delivery | Success rate giảm, failure ratio tăng, latency cao | Người nhận không nhận được thông báo đúng hạn |
| Telemetry | Metrics scrape thất bại, heartbeat không đến | Monitoring không còn nhìn thấy hệ thống |
| Capacity | Database pool, broker storage, connection pool gần đầy | Hệ thống sắp không thể tiếp nhận hoặc xử lý thêm |

Phân loại lỗi theo transport, method, workspace tier và error class. Không dùng token, channel ID hoặc nội dung message làm metric label.

## 5. Đo delivery success rate và độ trễ

Một chỉ số cơ bản là tỷ lệ delivery thành công trong cửa sổ thời gian:

\[
SuccessRate = \frac{SuccessfulDeliveries}{EligibleDeliveries} \times 100\%
\]

EligibleDeliveries cần được định nghĩa rõ. Ví dụ, delivery đã bị suppress vì event hết hạn không nên tính như một lần gửi thất bại. Delivery đang PENDING cũng chưa phải kết quả cuối. Có thể theo dõi riêng success rate theo transport, method và priority.

Độ trễ giao nhận nên đo từ lúc event được tiếp nhận tới khi Slack xác nhận gửi thành công:

\[
DeliveryLatency = SentAt - AcceptedAt
\]

Theo dõi p50, p95, p99 và tuổi delivery cũ nhất. Một success rate tổng thể có thể vẫn cao trong khi cảnh báo critical bị chậm; vì vậy cần phân tích theo priority và recipient class.

Ví dụ metric Prometheus:

    slack_delivery_attempts_total{transport="web_api",result="success"}
    slack_delivery_attempts_total{transport="web_api",result="rate_limited"}
    slack_delivery_duration_seconds_bucket{transport="web_api"}
    slack_delivery_queue_depth{priority="critical"}
    slack_delivery_oldest_age_seconds{priority="critical"}
    slack_worker_heartbeat_timestamp_seconds

Đây là tên metric gợi ý. Chọn label có cardinality hữu hạn như transport, priority và error class. Không gắn event_id, delivery_id, channel_id, team_id hoặc correlation ID vào label.

## 6. Cảnh báo theo triệu chứng và mức độ ảnh hưởng

Không nên page on-call cho mọi lần Slack trả 429 đơn lẻ. Hãy phân biệt lỗi thoáng qua, lỗi có ảnh hưởng kéo dài và lỗi cấu hình không thể tự phục hồi.

| Mức | Điều kiện ví dụ | Phản ứng |
|---|---|---|
| Informational | Một vài retry thành công trong giới hạn | Ghi metric/log; không page |
| Warning | 429 tăng, p95 latency tăng hoặc queue age vượt ngưỡng | Gửi cảnh báo tới operations channel độc lập hoặc ticket |
| Critical | Success rate giảm mạnh, oldest critical delivery vượt SLO, worker không hoạt động | Page on-call qua incident platform/SMS/voice |
| Configuration failure | Token revoked, thiếu scope hoặc webhook bị thu hồi | Báo owner tích hợp qua kênh độc lập; dừng retry vô ích |
| Monitoring failure | Scrape/heartbeat mất quá thời gian cho phép | Cảnh báo từ monitoring plane hoặc watchdog độc lập |

Các ngưỡng phải được hiệu chỉnh từ SLO và dữ liệu thực tế. Ví dụ có thể cảnh báo khi tỷ lệ lỗi vượt 10% trong 5 phút với ít nhất một lượng request tối thiểu, hoặc khi oldest critical delivery vượt 2 phút. Đây chỉ là điểm khởi đầu, không phải ngưỡng mặc định phù hợp cho mọi hệ thống.

Dùng for duration hoặc cửa sổ đánh giá để giảm false positive từ một spike ngắn. Tuy nhiên, lỗi xác thực như token bị revoke có thể cần cảnh báo ngay vì retry không sửa được nguyên nhân.

## 7. Ví dụ Prometheus alert rules

Có thể định nghĩa alert dựa trên metrics của sender. Ví dụ:

    groups:
      - name: slack-notification-health
        rules:
          - alert: SlackDeliveryFailureRatioHigh
            expr: |
              sum(rate(slack_delivery_attempts_total{result=~"failure|timeout"}[5m]))
              /
              clamp_min(sum(rate(slack_delivery_attempts_total[5m])), 0.001)
              > 0.10
            for: 5m
            labels:
              severity: warning
              service: support-notification-slack
            annotations:
              summary: Slack delivery failure ratio is elevated
              description: Check Slack API errors, network path, credentials and queue age.

          - alert: SlackCriticalDeliveryTooOld
            expr: slack_delivery_oldest_age_seconds{priority="critical"} > 120
            for: 2m
            labels:
              severity: critical
              service: support-notification-slack
            annotations:
              summary: Critical Slack notification is waiting too long
              description: Critical delivery backlog exceeds the configured age threshold.

          - alert: SlackWorkerHeartbeatMissing
            expr: time() - slack_worker_heartbeat_timestamp_seconds > 90
            for: 1m
            labels:
              severity: critical
              service: support-notification-slack
            annotations:
              summary: Slack notification worker heartbeat is stale
              description: Verify worker health, broker connectivity and deployment state.

Các metric và ngưỡng trong ví dụ cần khớp instrumentation thực tế. Với nhiều replica, heartbeat nên được thiết kế để phát hiện từng worker hoặc ít nhất xác định số worker đang hoạt động; một gauge toàn cục có thể bị replica khỏe che lấp replica chết. Công thức failure ratio cần xử lý trường hợp không có request và phân biệt retry attempt với delivery cuối cùng để không phóng đại tỷ lệ lỗi.

Alert rule chỉ phát hiện vấn đề. Hãy cấu hình Alertmanager hoặc incident platform gửi notification qua integration độc lập với Slack. Nếu route mặc định của Alertmanager vẫn gửi toàn bộ alert tới Slack, lỗi Slack sẽ làm mất chính cảnh báo này.

## 8. Cấu hình Alertmanager với receiver ngoài Slack

Ví dụ cấu hình minh họa một receiver email cho cảnh báo critical và một receiver incident platform qua webhook:

    route:
      receiver: operations-email
      group_by: [alertname, service, severity]
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 1h
      routes:
        - matchers:
            - severity="critical"
          receiver: incident-platform
          continue: false
        - matchers:
            - severity="warning"
          receiver: operations-email

    receivers:
      - name: operations-email
        email_configs:
          - to: on-call@example.com
            from: monitoring@example.com
            smarthost: smtp.example.net:587

      - name: incident-platform
        webhook_configs:
          - url: https://incident.example.net/api/alerts
            send_resolved: true

Đây là cấu hình khung; endpoint, SMTP authentication, TLS, secret reference và schema webhook phải theo provider thực tế. Không commit mật khẩu SMTP hoặc API token vào repository. Dùng secret file/environment injection được quản lý bởi nền tảng triển khai.

Có thể thêm Slack receiver để gửi bản sao khi Slack khỏe, nhưng critical route phải có receiver ngoài Slack. Tránh cấu hình fallback chỉ từ Slack receiver sang một channel Slack khác trong cùng workspace; đó vẫn là cùng dependency.

## 9. Phát hiện khi monitoring không còn nhìn thấy service

Một hệ thống có thể ngừng xuất metrics mà không phát ra metric “tôi đã chết”. Nếu alert chỉ dựa trên metric do service tự đẩy, monitoring có thể không biết service đã dừng.

Các cơ chế giảm rủi ro:

- Prometheus scrape target và alert up == 0.
- Blackbox probe kiểm tra health endpoint từ một vị trí độc lập.
- Heartbeat định kỳ từ worker tới monitoring store hoặc watchdog riêng.
- Dead-man's switch: một tín hiệu định kỳ phải xuất hiện; nếu mất quá hạn thì alert.
- Alert cho scrape failures, exporter unavailable và telemetry pipeline backlog.
- Giám sát chính monitoring/alert delivery path bằng một hệ thống bên ngoài.

Không chỉ kiểm tra /actuator/health của web process. Web server có thể khỏe trong khi worker chết, consumer bị pause hoặc queue không được xử lý. Cần health signal riêng cho ingress, outbox publisher, worker, broker connection và Slack API delivery.

## 10. Health check không nên phụ thuộc vào việc gửi message Slack

Spring Boot Actuator có thể expose health indicator cho thành phần nội bộ, nhưng health endpoint không nên gửi message thử tới Slack mỗi lần được probe. Điều đó vừa tạo traffic không cần thiết, vừa có thể gây rate limit và tạo vòng lặp khi health check liên tục thất bại.

Nên tách các trạng thái:

| Health signal | Kiểm tra |
|---|---|
| Liveness | Process còn chạy và event loop/thread chính không bị treo nghiêm trọng |
| Readiness | Instance có thể nhận công việc mới theo capacity và dependency cần thiết |
| Worker health | Consumer/worker đang poll, lease hoặc heartbeat đúng hạn |
| Queue health | Broker/database truy cập được và backlog còn trong capacity |
| Slack integration health | Kết quả các request Slack gần đây, auth status, 429 và latency |
| Out-of-band health | Kênh dự phòng có thể gửi và nhận xác nhận theo cơ chế kiểm tra riêng |

Slack integration có thể degraded trong khi process vẫn live. Không nhất thiết restart toàn bộ ứng dụng chỉ vì Slack API tạm thời lỗi; có thể giữ delivery trong queue, bật circuit breaker và báo qua đường dự phòng. Readiness policy cần cân nhắc liệu instance còn có thể persist event hay không.

## 11. Circuit breaker và chế độ degraded khi Slack lỗi

Khi Slack liên tục timeout hoặc trả 5xx, tiếp tục gọi ở tốc độ cao có thể làm tăng tải, tạo thêm lỗi và chiếm worker. Circuit breaker giúp tạm ngừng request tới dependency đang lỗi.

Trạng thái phổ biến:

- CLOSED: request được phép đi qua theo limiter bình thường.
- OPEN: tạm chặn request trong thời gian cooldown; delivery được lên lịch lại.
- HALF_OPEN: cho một số request thăm dò giới hạn để kiểm tra dependency đã phục hồi chưa.

Khi breaker mở:

1. Không gọi Slack cho mọi delivery mới.
2. Lưu delivery bền vững và đặt nextAttemptAt theo policy.
3. Giữ queue hữu hạn và áp dụng backpressure/coalescing nếu cần.
4. Gửi một alert trạng thái degraded qua kênh ngoài Slack.
5. Thực hiện probe có giới hạn khi tới thời điểm half-open.
6. Khi Slack phục hồi, drain backlog theo rate limiter, không tạo burst.

Không mở circuit chỉ vì một lỗi 429 mà không xét phạm vi rate limit và Retry-After. 429 thường cần cooldown theo phạm vi method/workspace/channel mà policy đã xác định; circuit breaker tổng thể có thể làm dừng cả traffic không bị giới hạn. Phân biệt rate limiter với circuit breaker: limiter bảo vệ quota; breaker ngăn gọi dependency đang thất bại.

## 12. Tránh alert storm và vòng lặp tự cảnh báo

Khi Slack lỗi, có thể hàng nghìn delivery thất bại cùng lúc. Nếu mỗi lần thất bại đều tạo một email/SMS mới, kênh dự phòng sẽ bị ngập và người trực khó nhận ra sự cố chính.

Các biện pháp:

- Group alert theo service, workspace tier, error class và incident fingerprint.
- Deduplicate cùng một lỗi trong một cửa sổ thời gian.
- Chỉ gửi transition như HEALTHY → DEGRADED và DEGRADED → RECOVERED.
- Dùng repeat interval để nhắc lại có giới hạn khi incident vẫn mở.
- Gộp số lượng delivery thất bại và queue age vào một alert summary.
- Giới hạn số SMS/voice page và dùng escalation policy.
- Không tạo một alert mới mỗi khi retry cùng delivery thất bại.

Đặc biệt, không để cảnh báo out-of-band khi gửi thất bại lại sinh ra một alert out-of-band mới theo cùng cách vô hạn. Có thể lưu alert state trong incident platform và cập nhật incident hiện tại thay vì tạo incident mới cho từng attempt.

## 13. Đặt ngưỡng và SLO theo mức độ quan trọng

Không phải mọi Slack notification có cùng yêu cầu giao nhận. Cảnh báo critical có thể cần được nhận trong vài phút; digest có thể chấp nhận trễ hơn. Đặt SLO theo lớp:

| Lớp | Ví dụ SLO nội bộ | Khi vi phạm |
|---|---|---|
| Critical | 99% delivery được Slack xác nhận trong 60 giây | Page on-call qua incident platform độc lập |
| High | 99% trong 5 phút | Warning/incident tùy mức ảnh hưởng |
| Normal | 95% trong 15 phút | Theo dõi queue và cảnh báo nếu backlog kéo dài |
| Digest/informational | Trong cửa sổ tổng hợp đã định nghĩa | Có thể trì hoãn hoặc gộp khi quá tải |

Các con số chỉ minh họa để thể hiện cách chia lớp; đặt mục tiêu thực tế từ yêu cầu nghiệp vụ, quota Slack và dữ liệu vận hành. Không dùng một SLO tổng hợp để che khuất delivery critical bị trễ.

Theo dõi error budget và thời gian degraded. Nếu đường gửi Slack lỗi nhưng delivery được lưu bền vững, sự cố vẫn ảnh hưởng tới latency SLO dù chưa mất dữ liệu. Nếu không thể persist event, mức độ nghiêm trọng cao hơn vì hệ thống có nguy cơ mất thông báo.

## 14. Nội dung out-of-band alert cần có gì?

Alert gửi qua SMS, email hoặc incident platform phải đủ ngắn để người trực hiểu tình trạng và biết nơi điều tra. Không cần sao chép toàn bộ payload Slack.

Thông tin nên có:

- Tên service và môi trường.
- Tình trạng: degraded, unavailable hoặc recovered.
- Triệu chứng: tỷ lệ lỗi, HTTP status/error class, queue age hoặc worker heartbeat.
- Thời điểm bắt đầu và thời gian kéo dài.
- Mức độ ảnh hưởng: loại thông báo nào đang bị chậm hoặc không gửi được.
- Correlation/incident reference nội bộ nếu có.
- Link tới dashboard, logs và runbook có phân quyền.
- Hành động đầu tiên hoặc nhóm sở hữu tích hợp.

Không gửi bot token, webhook URL, Signing Secret, raw Authorization header hoặc nội dung message khách hàng qua kênh dự phòng. Nếu có channel ID/user ID, chỉ đưa vào khi thực sự cần và phù hợp chính sách dữ liệu.

Ví dụ nội dung alert:

    Title: CRITICAL - Slack notification delivery degraded (production)
    Started: 2026-12-13 10:15 UTC
    Symptoms: Slack Web API timeout rate 42% over 5 minutes
    Impact: Critical notification queue oldest age is 4m 20s
    State: Circuit breaker OPEN
    Next action: Check Slack API status, egress connectivity and worker dashboard
    Runbook: https://ops.example.net/runbooks/slack-delivery

Các giá trị và URL trong ví dụ là giả định. Link runbook cần yêu cầu xác thực và không chứa secret trong query string.

## 15. Bảo vệ kênh dự phòng

Kênh ngoài Slack có thể mang thông tin vận hành nhạy cảm, vì vậy cũng cần bảo mật và kiểm soát quyền.

- Lưu API key, SMTP credential, SMS provider secret trong secret manager.
- Giới hạn service account chỉ gửi tới on-call group đã phê duyệt.
- Dùng TLS và xác thực webhook receiver.
- Kiểm tra chữ ký webhook từ monitoring provider nếu provider hỗ trợ.
- Không cho event nghiệp vụ tùy ý kích hoạt SMS/voice; chỉ alert severity đã định nghĩa mới được page.
- Che thông tin cá nhân và nội dung customer payload.
- Audit người nhận, escalation và trạng thái acknowledgment.
- Đặt rate cap và budget cho SMS/voice để tránh chi phí ngoài kiểm soát.
- Xoay credential và kiểm tra destination khi thay đổi on-call roster.

Không đưa URL webhook hoặc API key của incident platform vào Slack message. Không dùng một secret cho cả Slack và out-of-band integration; tách credential và quyền truy cập.

## 16. Kiểm tra đường dự phòng có hoạt động không

Một cấu hình email/SMS trong repository chưa chứng minh đường dự phòng thực sự hoạt động. Cần kiểm tra định kỳ từ monitoring plane tới đúng người nhận và xác nhận trạng thái.

Các cách kiểm tra:

- Synthetic alert định kỳ với nội dung đánh dấu test, tới receiver thử nghiệm.
- Kiểm tra webhook endpoint của incident platform và xác minh acknowledgment.
- Kiểm tra SMTP/API provider health bằng probe phù hợp.
- Dead-man's switch: watchdog độc lập phát hiện heartbeat không đến.
- Diễn tập failover: mô phỏng Slack API lỗi và xác nhận alert đi qua đường khác.
- Kiểm tra escalation khi người trực không acknowledge.

Không gửi synthetic alert tới người trực production quá thường xuyên. Dùng receiver thử nghiệm hoặc lịch kiểm tra được thống nhất. Đảm bảo test không tạo incident production thật hoặc kích hoạt voice call ngoài ý muốn.

## 17. Runbook khi Slack notification bị gián đoạn

Khi nhận out-of-band alert, người trực cần biết thứ tự kiểm tra để khôi phục dịch vụ và bảo toàn backlog.

1. **Xác định phạm vi:** toàn bộ workspace, một installation, một method hay một channel.
2. **Kiểm tra Slack status:** xem Slack có sự cố công khai ảnh hưởng API hay không.
3. **Kiểm tra network path:** DNS, proxy, TLS, egress firewall và timeout từ worker tới Slack.
4. **Kiểm tra credential:** token revoked, scope thiếu, app uninstall hoặc webhook bị thu hồi.
5. **Kiểm tra queue/worker:** backlog, oldest age, consumer lag, executor saturation và database/outbox.
6. **Kiểm tra limiter/breaker:** Retry-After, cooldown, circuit state và concurrency.
7. **Khôi phục có kiểm soát:** sửa nguyên nhân, probe thành công, đóng breaker và drain backlog theo rate limit.
8. **Đối soát:** kiểm tra UNKNOWN để tránh gửi trùng và xác minh delivery critical.
9. **Đóng incident:** ghi thời gian bắt đầu/kết thúc, nguyên nhân, ảnh hưởng và action phòng ngừa.

Không xóa queue hoặc reset trạng thái delivery chỉ để làm dashboard xanh. Giữ audit và đối soát message đã có thể được Slack nhận trước khi retry.

## 18. Kiểm thử tình huống Slack hỏng và failover

Kiểm thử phải chứng minh hệ thống vẫn phát hiện và báo sự cố khi Slack không thể nhận message.

**Slack API outage:** mock timeout/5xx trong một khoảng thời gian; xác nhận delivery được retry/defer và out-of-band alert được phát một lần theo grouping policy.

**Authentication failure:** trả invalid_auth hoặc token_revoked; xác nhận retry tự động dừng hoặc chuyển trạng thái blocked, owner nhận alert ngoài Slack.

**Rate limit:** trả 429 với Retry-After; xác nhận sender tuân thủ cooldown, không page cho từng attempt và cảnh báo khi backlog/latency vượt ngưỡng.

**Worker failure:** dừng consumer hoặc làm heartbeat stale; monitoring độc lập phát hiện worker không hoạt động.

**Queue/storage failure:** mô phỏng broker hoặc database unavailable; xác nhận ingress không ACK công việc chưa persist và monitoring plane vẫn báo được sự cố.

**Telemetry failure:** ngắt scrape hoặc exporter; xác nhận alert up == 0/dead-man's switch phát hiện mất dữ liệu.

**Out-of-band failure:** làm hỏng integration email/incident platform trong môi trường test; xác nhận watchdog hoặc receiver thứ hai phát hiện, đồng thời không tạo vòng lặp alert storm.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Slack API timeout kéo dài | Alert đi qua incident platform/email độc lập |
| Bot token bị revoke | Alert cấu hình được gửi ngoài Slack; không retry vô hạn |
| HTTP 429 tăng trong thời gian ngắn | Tôn trọng Retry-After; không tạo page cho từng request |
| Worker chết nhưng web process còn sống | Worker heartbeat alert được kích hoạt |
| Queue age vượt SLO critical | On-call được page qua đường dự phòng |
| Metrics scrape ngừng | Monitoring phát hiện target/heartbeat mất |
| Slack phục hồi | Breaker half-open/closed và backlog drain có giới hạn |
| Alert receiver ngoài Slack lỗi | Watchdog/receiver độc lập phát hiện |
| Cùng incident tiếp tục phát sinh lỗi | Alert được group/deduplicate, không tạo storm |

## 19. Ví dụ Spring: phát tín hiệu sức khỏe ra monitoring plane

Notification service nên xuất metric và health state; một hệ thống khác chịu trách nhiệm đánh giá và gửi cảnh báo. Ví dụ dùng Micrometer:

    @Component
    public class SlackDeliveryMetrics {
        private final Counter attempts;
        private final Counter successes;
        private final Counter failures;
        private final AtomicLong oldestCriticalAge = new AtomicLong();
        private final AtomicLong workerHeartbeatEpochSeconds = new AtomicLong();

        public SlackDeliveryMetrics(MeterRegistry registry) {
            this.attempts = registry.counter(
                "slack.delivery.attempts", "transport", "web_api");
            this.successes = registry.counter(
                "slack.delivery.successes", "transport", "web_api");
            this.failures = registry.counter(
                "slack.delivery.failures", "transport", "web_api");

            Gauge.builder("slack.delivery.oldest.critical.age", oldestCriticalAge, AtomicLong::get)
                .register(registry);
            Gauge.builder("slack.worker.heartbeat.timestamp", workerHeartbeatEpochSeconds, AtomicLong::get)
                .register(registry);
        }

        public void recordAttempt() { attempts.increment(); }
        public void recordSuccess() { successes.increment(); }
        public void recordFailure() { failures.increment(); }
        public void updateOldestCriticalAge(long seconds) { oldestCriticalAge.set(seconds); }
        public void heartbeat() {
            workerHeartbeatEpochSeconds.set(Instant.now().getEpochSecond());
        }
    }

Ví dụ rút gọn để minh họa instrumentation; production cần đặt tên metric theo convention của Micrometer/Prometheus, quản lý lifecycle gauge và phân biệt attempt với delivery outcome. Không tạo tag động theo event/channel. Worker heartbeat phải được cập nhật từ worker thực sự, không phải chỉ từ web process.

Alert evaluator bên ngoài scrape metric và route alert tới incident platform/email. Nếu Slack lỗi, metric vẫn được xuất qua endpoint monitoring; không gọi Slack từ recordFailure() để báo lỗi. Việc gửi alert được thực hiện bởi monitoring plane độc lập.

## 20. Quy trình khôi phục và xác nhận đã phục hồi

Khi Slack trở lại, không chỉ đóng incident vì một probe thành công. Xác nhận các điều kiện:

- Probe Web API thành công với credential và scope phù hợp.
- Incoming Webhook destination quan trọng đã được kiểm tra nếu luồng đó được dùng.
- Tỷ lệ lỗi và latency trở về ngưỡng bình thường trong một khoảng quan sát.
- Worker consumer hoạt động và queue age đang giảm.
- Không có backlog critical quá hạn chưa được xử lý.
- UNKNOWN delivery đã được đối soát hoặc có quyết định xử lý.
- Rate limiter và circuit breaker trở lại trạng thái phù hợp.

Gửi recovery notification qua incident platform/email để người trực biết Slack đã hoạt động. Sau đó có thể gửi bản tóm tắt vào Slack khi kênh trở lại, nhưng không dùng Slack recovery message làm bằng chứng duy nhất rằng incident đã đóng.

Nếu một số workspace vẫn lỗi trong khi workspace khác khỏe, chỉ đóng alert ở phạm vi đã phục hồi. Trạng thái toàn cục có thể là DEGRADED cho tới khi các installation quan trọng được xác nhận.

## 21. Ví dụ tổng hợp: Slack API lỗi trong giờ cao điểm

Trong giờ cao điểm, sender bắt đầu nhận nhiều timeout và HTTP 5xx từ Slack. Worker ghi metrics về failure rate, latency và oldest critical delivery age. Prometheus scrape metrics độc lập với Slack và phát hiện tỷ lệ lỗi vượt ngưỡng trong 5 phút. Alertmanager route cảnh báo critical tới incident platform qua integration đã cấu hình; on-call nhận page và mở dashboard.

Notification service mở circuit breaker cho nhóm request bị ảnh hưởng, giữ delivery trong outbox và tiếp tục nhận event trong giới hạn storage. Những event lặp được coalesce theo policy; critical delivery được giữ ưu tiên. Không có worker nào cố gửi thêm message “Slack đang lỗi” vào Slack.

Người trực kiểm tra Slack status, egress network và log theo correlation ID. Họ xác định lỗi nằm ở đường kết nối outbound của một cụm worker, khôi phục proxy rồi thực hiện probe có giới hạn. Circuit breaker chuyển half-open, một số request thử nghiệm thành công, sau đó đóng lại. Scheduler drain backlog theo rate limiter, kiểm tra delivery UNKNOWN để tránh gửi trùng và xác nhận critical queue age giảm.

Monitoring plane gửi recovery notification qua incident platform. Khi Slack ổn định đủ lâu, service có thể gửi một bản tóm tắt recovery vào channel vận hành. Lịch sử alert, retry và thời gian degraded vẫn nằm ở monitoring/incident platform để phục vụ post-incident review.

Một hệ thống Slack notification đáng tin cậy phải có khả năng báo khi chính Slack integration hoặc pipeline gửi bị hỏng. Tách operations alert khỏi business notification, giám sát từ bên ngoài, chọn receiver độc lập, grouping để tránh alert storm và diễn tập failover định kỳ. Khi đó, Slack vẫn là kênh giao tiếp chính trong điều kiện bình thường, còn đội vận hành vẫn nhận được tín hiệu cần thiết khi Slack không còn hoạt động.
