# Health check của ứng dụng và kiểm tra phụ thuộc Slack có giới hạn

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring nhận yêu cầu hoặc sự kiện nghiệp vụ, lưu notification vào outbox/queue rồi gửi tới Slack bằng Incoming Webhooks hoặc Slack Web API. Khi triển khai nhiều instance, Kubernetes và hệ thống giám sát cần biết process có hoạt động, có thể nhận công việc mới và có gặp sự cố ở phụ thuộc bên ngoài hay không.

Health check cần phân biệt tình trạng của chính ứng dụng với tình trạng Slack. Nếu gọi Slack trên mỗi lần Kubernetes kiểm tra readiness hoặc liveness, một workspace bị chậm có thể khiến pod bị đánh dấu không khỏe, bị restart hoặc bị loại khỏi service dù pod vẫn có thể nhận và lưu notification vào outbox. Khi tất cả pod cùng probe Slack liên tục, chính health check còn tạo thêm request, làm tăng rate limit và gây nhiễu lúc Slack đang gặp sự cố.

Thiết kế phù hợp gồm ba loại probe của ứng dụng — liveness, readiness và startup — cùng một kiểm tra phụ thuộc Slack riêng, có timeout, tần suất và concurrency giới hạn. Health endpoint đọc trạng thái probe đã được cập nhật gần đây; không tự gọi Slack đồng bộ mỗi khi endpoint được truy cập.

## Phân biệt liveness, readiness và startup

Ba probe có mục đích khác nhau:

| Probe | Câu hỏi | Khi thất bại, Kubernetes thường làm gì? | Nên kiểm tra |
| --- | --- | --- | --- |
| Liveness | Process còn sống và có thể tiếp tục chạy không? | Restart container | Lỗi nội bộ nghiêm trọng như deadlock hoặc trạng thái process không thể phục hồi |
| Readiness | Instance có thể nhận thêm traffic/công việc mới không? | Tạm loại pod khỏi Service endpoints | Dependency nội bộ bắt buộc để nhận và lưu công việc, trạng thái drain, khả năng tiếp nhận |
| Startup | Ứng dụng đã khởi động đủ để các probe khác bắt đầu chưa? | Tiếp tục chờ startup; hết ngưỡng thì restart | Thời gian khởi động, cấu hình, migration và bootstrap cần thiết |

Không đưa mọi dependency vào liveness. Nếu database hoặc Slack tạm thời mất kết nối, restart process thường không giải quyết nguyên nhân; liveness fail có thể tạo vòng lặp restart và tăng tải khi dependency đang phục hồi.

Readiness cũng phải gắn với hợp đồng của ứng dụng. Với sender có transactional outbox, nếu database còn hoạt động và app có thể nhận rồi lưu notification bền vững, Slack outage thường không làm app mất khả năng nhận việc. Pod có thể vẫn ready để tiếp nhận notification, trong khi worker giữ backlog và retry sau. Nếu ứng dụng gửi đồng bộ và không có nơi lưu bền vững, Slack có thể là dependency bắt buộc cho request đó; khi ấy nên từ chối request cụ thể hoặc đánh dấu readiness theo chính sách dịch vụ, nhưng không biến lỗi Slack thành liveness failure.

## Mô hình health cho Slack notification service

Một mô hình thường dùng:

```text
Kubernetes / Load balancer
       |
       +--> /actuator/health/liveness
       |       `-- trạng thái process/JVM
       |
       +--> /actuator/health/readiness
       |       |-- readinessState
       |       |-- database (nếu cần ghi outbox)
       |       `-- broker (nếu cần nhận event)
       |
       +--> /actuator/health/startup hoặc liveness cho startupProbe
       |
       `--> /actuator/health/slack (giám sát riêng, không dùng làm liveness)
                `-- snapshot của lần kiểm tra Slack gần nhất

Probe scheduler (tần suất giới hạn)
       |
       +--> Slack Web API auth.test
       `--> canary delivery có kiểm soát (nếu cần end-to-end)
```

`/actuator/health/slack` chỉ phản ánh trạng thái dependency đã đo gần đây. Nếu chưa có snapshot, snapshot quá cũ hoặc probe bị lỗi, endpoint có thể báo `UNKNOWN`/`DOWN` theo chính sách. Việc này không tự động làm readiness hoặc liveness thất bại trừ khi nhóm vận hành chủ động đưa health contributor đó vào group tương ứng.

## Những dependency nào thuộc readiness?

Chọn dependency theo khả năng thực hiện hợp đồng nhận việc:

| Dependency | Có nên đưa vào readiness? | Lý do |
| --- | --- | --- |
| Database chứa outbox | Thường có, nếu app phải ghi notification bền vững trước khi trả accepted | DB không ghi được thì app không thể bảo đảm giữ yêu cầu |
| Message broker | Có nếu app phải tiêu thụ event trực tiếp và không có cơ chế buffer khác | Không nhận được event thì instance không thực hiện vai trò consumer |
| Secret/config provider | Có trong startup hoặc readiness nếu credential/config là bắt buộc và không có cache hợp lệ | Không thể gửi khi thiếu cấu hình cần thiết; tránh gọi secret manager trên mỗi probe |
| Redis/shared rate limiter | Tùy kiến trúc; có thể bắt buộc nếu mọi gửi phải tuân thủ limiter phân tán | Nếu Redis lỗi, có thể cần tạm dừng gửi nhưng vẫn nhận/lưu outbox |
| Slack Web API | Thường không đưa vào readiness của pod có outbox bền vững | Slack outage nên làm backlog tăng, không khiến mọi pod bị loại khỏi service |
| Incoming Webhook | Thường theo dõi riêng như Slack API | Không có phép ping không gây side effect; gửi thử tạo message thật |
| Hệ thống on-call/paging | Tùy vai trò của app | Có thể là kênh phụ trợ, không nhất thiết ngăn app nhận notification |

Đừng đánh dấu readiness `DOWN` chỉ vì một route hoặc một workspace bị lỗi credential. Với multi-workspace, một installation bị revoke không có nghĩa toàn bộ service không thể tiếp nhận công việc. Route cụ thể có thể chuyển sang trạng thái `BLOCKED`/`NEEDS_REAUTH`, trong khi các tenant khác tiếp tục hoạt động.

## Cấu hình Spring Boot Actuator

Spring Boot Actuator hỗ trợ health groups cho liveness và readiness. Ví dụ cấu hình:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db
        slack:
          include: slackDependency
```

Nếu app dùng broker bắt buộc để nhận event, có thể thêm health contributor tương ứng vào readiness group. Không thêm `slackDependency` vào liveness. Chỉ thêm vào readiness nếu hợp đồng dịch vụ thực sự yêu cầu Slack sẵn sàng trước khi nhận request và app không có outbox/queue để đệm.

Với Spring Boot Actuator, endpoint thường có dạng:

| Endpoint | Mục đích |
| --- | --- |
| `/actuator/health` | Trạng thái tổng hợp |
| `/actuator/health/liveness` | Liveness probe |
| `/actuator/health/readiness` | Readiness probe |
| `/actuator/health/slack` | Health group tùy chỉnh cho Slack dependency |

Tên group và contributor phải khớp cấu hình thực tế. Health endpoint cần được expose có chọn lọc và bảo vệ bằng network policy, management port riêng hoặc xác thực phù hợp. Không bật `show-details: always` trên endpoint có thể truy cập công khai. Không đưa token, webhook URL, channel list hoặc raw exception vào health details.

## Kubernetes probes

Ví dụ Pod spec dùng startup, liveness và readiness riêng:

```yaml
spec:
  containers:
    - name: slack-notification
      ports:
        - name: http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        periodSeconds: 5
        failureThreshold: 24
      livenessProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
```

Startup probe cho ứng dụng đủ thời gian khởi tạo; khi startup probe chưa thành công, Kubernetes chưa bắt đầu áp dụng liveness/readiness như bình thường. Ví dụ trên chỉ là baseline; chọn `failureThreshold`, `periodSeconds` và timeout theo thời gian startup đo được. Health endpoint nội bộ phải trả nhanh và không phụ thuộc một HTTP call tới Slack.

Không đặt probe timeout dài hơn nhiều so với chu kỳ probe. Một endpoint health bị treo vì chờ Slack sẽ làm Kubernetes đánh giá pod không khỏe dù JVM vẫn xử lý công việc khác.

## Kiểm tra Slack không nên chạy trên mỗi health request

Kubernetes có thể gọi readiness nhiều lần mỗi phút trên mỗi pod. Nếu mỗi request gọi `auth.test`, với 20 pod và chu kỳ 5 giây, hệ thống có thể phát sinh hàng trăm request kiểm tra mỗi phút mà không phục vụ notification nào.

Thiết kế nên tách hai phần:

1. **Probe scheduler:** chủ động kiểm tra Slack theo chu kỳ thấp, có timeout và giới hạn concurrency.
2. **Health endpoint:** đọc snapshot kết quả gần nhất trong memory hoặc cache cục bộ và trả về ngay.

Nhờ vậy, health endpoint thường hoàn tất trong vài mili giây và không tạo request Slack mới. Snapshot cần có `checkedAt`, trạng thái, nhóm lỗi và tuổi dữ liệu để người vận hành biết kết quả còn mới hay đã stale.

## Chọn phép kiểm tra Slack phù hợp

Không phải mọi phương thức kiểm tra đều chứng minh được cùng một điều:

| Cách kiểm tra | Có thể xác nhận | Không xác nhận được |
| --- | --- | --- |
| DNS/TCP/TLS tới Slack host | Đường mạng và TLS tới host có thể thiết lập | Token hợp lệ, bot có quyền vào channel hoặc message được đăng |
| Slack Web API `auth.test` | Token được chấp nhận và Slack trả thông tin auth context | Bot có quyền gửi tới channel cụ thể hoặc notification đã tới người dùng |
| `chat.postMessage` tới channel test | Bot có thể đăng message vào channel test tại thời điểm kiểm tra | Mọi channel/tenant khác đều hoạt động; người dùng đã nhận push |
| Incoming Webhook canary | Webhook URL cụ thể có thể đăng message test vào đích đã cấu hình | Các webhook khác hoạt động; không tạo side effect |
| Quan sát delivery thật | Các notification thực tế thành công/thất bại | Chưa chắc bao phủ mọi route nếu traffic thấp |

`auth.test` là kiểm tra nhẹ hơn việc đăng message nhưng vẫn là Web API call có xác thực. Chỉ gọi theo chu kỳ có giới hạn. Nó không chứng minh `chat.postMessage` có thể gửi tới một channel private hoặc channel mà bot chưa tham gia.

Incoming Webhook không có một thao tác ping tổng quát, an toàn và không tạo message. Gửi request tới webhook là một lần đăng nội dung. Không gọi webhook URL rỗng, gửi payload giả vào channel production hoặc dùng HTTP HEAD như bằng chứng webhook hoạt động nếu endpoint không định nghĩa hợp đồng HEAD. Hãy quan sát delivery thực tế hoặc gửi canary có chủ đích tới channel kiểm thử riêng.

## Thiết kế probe có timeout, cache và concurrency giới hạn

Probe phải có các giới hạn độc lập:

- Timeout kết nối và response ngắn, ví dụ 1–2 giây tùy network/SLO.
- Chu kỳ kiểm tra đủ thưa, ví dụ mỗi 30–120 giây, có jitter để tránh mọi pod gọi cùng lúc.
- Chỉ một probe đang chạy cho mỗi installation hoặc probe key.
- Giới hạn số installation được kiểm tra mỗi vòng; không quét hàng chục nghìn workspace cùng lúc.
- Cache kết quả với `checkedAt` và thời hạn stale rõ ràng.
- Backoff khi Slack trả `429`, `5xx` hoặc lỗi mạng; tôn trọng `Retry-After`.
- Không retry liên tục trong health endpoint.

Ví dụ snapshot:

```java
public record SlackProbeSnapshot(
    boolean available,
    String errorCategory,
    Instant checkedAt
) {}
```

Snapshot không lưu token, raw response body, webhook URL hoặc message text. `errorCategory` nên là một nhóm bounded như `AUTH`, `RATE_LIMIT`, `NETWORK`, `TIMEOUT`, `SERVER` hoặc `UNKNOWN`.

### Scheduler tránh probe chồng lấn

Ví dụ đơn giản dùng `AtomicBoolean` để ngăn hai lần kiểm tra chạy đồng thời trong cùng một instance:

```java
@Component
public class SlackProbeScheduler {
    private final SlackProbeClient probeClient;
    private final AtomicReference<SlackProbeSnapshot> snapshot =
        new AtomicReference<>();
    private final AtomicBoolean inFlight = new AtomicBoolean(false);
    private final Clock clock;

    public SlackProbeScheduler(SlackProbeClient probeClient, Clock clock) {
        this.probeClient = probeClient;
        this.clock = clock;
    }

    @Scheduled(fixedDelayString = "${notification.slack.probe.fixed-delay-ms:60000}")
    public void refresh() {
        if (!inFlight.compareAndSet(false, true)) {
            return;
        }

        try {
            ProbeResult result = probeClient.authTest(Duration.ofSeconds(2));
            snapshot.set(new SlackProbeSnapshot(
                result.available(),
                result.errorCategory(),
                clock.instant()));
        } catch (Exception ex) {
            snapshot.set(new SlackProbeSnapshot(
                false,
                classifySafeCategory(ex),
                clock.instant()));
        } finally {
            inFlight.set(false);
        }
    }

    public Optional<SlackProbeSnapshot> current() {
        return Optional.ofNullable(snapshot.get());
    }
}
```

`SlackProbeClient` phải tự áp dụng timeout ở HTTP transport, không chỉ dựa vào scheduler. `classifySafeCategory` chỉ trả mã lỗi đã chuẩn hóa; không đưa exception message hoặc URL vào snapshot. `fixedDelay` tính từ khi lần chạy trước kết thúc; trong production nên thêm jitter và cấu hình retry/backoff phù hợp.

`AtomicBoolean` chỉ ngăn overlap trong một JVM. Nếu nhiều replica cùng kiểm tra một installation, chúng vẫn có thể gọi Slack đồng thời. Có thể chia lịch probe theo instance, dùng shared lease/distributed scheduler, hoặc chỉ chọn một probe leader. Đừng thêm distributed lock nếu chu kỳ thấp và tải nhỏ không cần thiết; nhưng phải tính tổng request từ tất cả replica khi chọn cadence.

### HealthIndicator chỉ đọc snapshot

Health indicator không thực hiện network call. Nó chỉ đọc snapshot đã có:

```java
@Component("slackDependency")
public class SlackDependencyHealthIndicator implements HealthIndicator {
    private final SlackProbeScheduler probeScheduler;
    private final Clock clock;
    private final Duration maxAge = Duration.ofMinutes(3);

    public SlackDependencyHealthIndicator(
            SlackProbeScheduler probeScheduler,
            Clock clock) {
        this.probeScheduler = probeScheduler;
        this.clock = clock;
    }

    @Override
    public Health health() {
        Optional<SlackProbeSnapshot> current = probeScheduler.current();
        if (current.isEmpty()) {
            return Health.unknown()
                .withDetail("dependency", "slack")
                .withDetail("state", "not_checked")
                .build();
        }

        SlackProbeSnapshot snapshot = current.get();
        Duration age = Duration.between(snapshot.checkedAt(), clock.instant());
        if (age.compareTo(maxAge) > 0) {
            return Health.unknown()
                .withDetail("dependency", "slack")
                .withDetail("state", "stale")
                .build();
        }

        if (!snapshot.available()) {
            return Health.down()
                .withDetail("dependency", "slack")
                .withDetail("errorCategory", snapshot.errorCategory())
                .withDetail("checkedAt", snapshot.checkedAt())
                .build();
        }

        return Health.up()
            .withDetail("dependency", "slack")
            .withDetail("checkedAt", snapshot.checkedAt())
            .build();
    }
}
```

Trong triển khai thực tế, đưa `maxAge` vào cấu hình và xử lý clock skew nếu snapshot được chia sẻ giữa host. Health details chỉ nên chứa dependency, category và timestamp. Không đưa `team_id`, bot user, token, webhook URL hoặc response body vào endpoint có thể bị truy cập rộng.

## Gọi `auth.test` một cách an toàn

`auth.test` giúp xác minh token và auth context của installation. Dùng token từ installation store/secret provider, không truyền token qua request bên ngoài. Ví dụ với `WebClient`:

```java
public ProbeResult authTest(String botToken, Duration timeout) {
    SlackAuthTestResponse response = webClient.post()
        .uri("https://slack.com/api/auth.test")
        .headers(headers -> headers.setBearerAuth(botToken))
        .retrieve()
        .bodyToMono(SlackAuthTestResponse.class)
        .timeout(timeout)
        .block(timeout.plusMillis(250));

    if (response == null) {
        return ProbeResult.failure("UNKNOWN");
    }
    return response.ok()
        ? ProbeResult.success()
        : ProbeResult.failure(mapSlackError(response.error()));
}
```

Đây là ví dụ minh họa; `SlackAuthTestResponse` là DTO nội bộ ánh xạ JSON `ok` và `error`. Cấu hình connect timeout, response timeout và connection pool ở HTTP client. Không bật wire logging có thể ghi `Authorization` header. `retrieve()` cũng có thể ném exception với HTTP status lỗi; bắt và phân loại riêng `429`, `5xx`, timeout, DNS/TLS và lỗi xác thực.

`auth.test` chỉ xác nhận token được chấp nhận. Nếu cần kiểm tra quyền gửi tới một channel, phải có canary delivery riêng trong channel test được cấu hình trước. Không đăng một message canary mới mỗi lần Kubernetes hỏi readiness.

## Health check trong mô hình nhiều workspace

Với nhiều workspace installation, không nên chạy probe cho tất cả installation trong mỗi health request. Hãy chọn chính sách theo quy mô:

- **Một workspace nội bộ:** có thể probe installation duy nhất theo chu kỳ và cache snapshot.
- **Một số workspace cố định:** probe theo lịch so le, mỗi lần một installation hoặc một nhóm nhỏ.
- **SaaS nhiều tenant:** chỉ probe installation đang hoạt động và có traffic, giới hạn số probe mỗi chu kỳ; dùng sampling hoặc canary cho một tập đại diện.
- **Workspace không có traffic:** không cần probe liên tục chỉ để giữ trạng thái xanh; trạng thái có thể là `NOT_RECENTLY_CHECKED`.
- **Installation bị revoke:** ghi trạng thái route/installation `NEEDS_REAUTH`; không biến lỗi một tenant thành service-wide liveness failure.

Metric labels không nên chứa mọi `team_id`. Metrics tổng hợp có thể phân theo `workspace_class`, `installation_type` hoặc `probe_result`; log có thể ghi installation reference theo quyền truy cập. Điều này giúp theo dõi mà không làm cardinality tăng theo tenant.

## Canary delivery để kiểm tra end-to-end

`auth.test` không xác minh toàn bộ đường gửi message. Nếu cần kiểm tra end-to-end, dùng synthetic canary có kiểm soát:

1. Tạo một channel test riêng, không có người dùng cần nhận cảnh báo production.
2. Dùng installation/route test với quyền tối thiểu.
3. Gửi message canary theo lịch thấp, ví dụ vài phút một lần hoặc theo yêu cầu vận hành.
4. Dùng nội dung cố định, không mention và không chứa dữ liệu khách hàng.
5. Lưu `canary_id`, timestamp và response result; tránh tạo message trùng không cần thiết.
6. Theo dõi việc message xuất hiện bằng API/event phù hợp nếu cần xác nhận sâu hơn.
7. Đặt timeout, rate limit và alert riêng cho canary.

Canary là message thật và có side effect. Không dùng channel production hoặc mention `@here`/`@channel` cho synthetic test. Với Incoming Webhooks, đây là cách kiểm tra delivery thực tế hữu ích hơn một request ping giả; nhưng phải chấp nhận message canary được đăng vào đích test.

Canary thành công chứng minh route/installation cụ thể tại thời điểm đó. Nó không chứng minh tất cả workspace, channel, user hoặc thiết bị nhận push đều hoạt động. Không diễn giải thành “người dùng đã nhận notification”.

## Circuit breaker và xử lý khi Slack outage

Health check không nên tự tạo retry storm. Khi Slack trả `429`, tôn trọng `Retry-After`; khi gặp `5xx` hoặc lỗi mạng, dùng backoff và circuit breaker cho đường gửi nếu phù hợp. Circuit breaker bảo vệ worker khỏi tiếp tục gọi một dependency đang lỗi; nó không cần làm pod liveness fail.

Với outbox:

- Tiếp tục nhận và lưu notification nếu database/broker còn khỏe.
- Tạm hoãn delivery theo cooldown hoặc circuit breaker.
- Giữ backlog và `next_attempt_at` bền vững.
- Đặt giới hạn backlog/retention và cảnh báo khi tuổi notification vượt SLA.
- Khi Slack phục hồi, mở circuit theo chính sách half-open và giới hạn số request thử.

Với synchronous delivery không có outbox, trả lỗi phù hợp cho caller khi Slack không khả dụng; không giả vờ đã gửi thành công. Có thể đưa readiness vào `REFUSING_TRAFFIC` nếu service không thể đáp ứng hợp đồng nhận request, nhưng cần cân nhắc tác động của việc loại toàn bộ replica và tránh restart loop.

## Không để health check làm lộ credential hoặc topology

Health endpoint thường được scraper, kubelet và hệ thống monitoring truy cập. Chỉ trả dữ liệu cần thiết:

```json
{
  "status": "DOWN",
  "components": {
    "slackDependency": {
      "status": "DOWN",
      "details": {
        "dependency": "slack",
        "errorCategory": "AUTH",
        "checkedAt": "2026-12-13T12:30:00Z"
      }
    }
  }
}
```

Đây là ví dụ payload đã làm sạch. Không trả `bot_token`, webhook URL, signing secret, raw OAuth response, channel list, tenant name, exception message hoặc nội dung notification. Dùng `show-details: never` ở endpoint công khai và chỉ mở health group chi tiết cho mạng quản trị nếu cần.

Không dùng HTTP `200` cho mọi tình trạng nếu kubelet cần status code để quyết định probe. Spring Actuator ánh xạ trạng thái health sang HTTP status theo cấu hình mặc định; kiểm tra mapping của custom status nếu dùng. Tránh custom status không được cấu hình rõ khiến group trả mã ngoài dự kiến.

## Metrics và alert cho health/dependency

Health endpoint cho biết trạng thái hiện tại; metrics giúp thấy xu hướng. Có thể theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| `slack_dependency_probe_total` | Tổng probe theo result/category bounded |
| `slack_dependency_probe_duration` | Thời gian `auth.test` hoặc canary |
| `slack_dependency_last_success_timestamp` | Thời điểm probe thành công gần nhất |
| `slack_dependency_snapshot_age` | Tuổi snapshot hiện tại |
| `slack_delivery_errors_total` | Lỗi delivery thực tế theo method/error class |
| `slack_delivery_backlog` | Số notification đang chờ |
| `slack_delivery_oldest_pending_age` | Tuổi notification pending lâu nhất |
| `slack_rate_limit_total` | Số lần nhận `429` |

Giữ labels bounded như `probe_type`, `result`, `error_category`, `workspace_class`. Không dùng bot token, webhook URL, notification ID hoặc mọi team ID làm metric labels.

Alert nên phân biệt dependency outage với ứng dụng chết:

- Slack probe fail nhưng DB/outbox khỏe: cảnh báo dependency và backlog, không restart pod.
- Readiness fail do database bắt buộc không ghi được: cảnh báo app không thể nhận việc bền vững.
- Liveness fail: điều tra JVM/process, deadlock hoặc lỗi nội bộ không phục hồi.
- Canary fail nhưng `auth.test` pass: kiểm tra channel permission, route và khả năng đăng message.
- Snapshot stale: kiểm tra scheduler/credential provider; không tự coi là Slack outage nếu probe chưa chạy.

Nếu Slack là kênh thông báo duy nhất, cảnh báo Slack outage không thể chỉ gửi qua Slack. Cần có kênh giám sát dự phòng như PagerDuty, email vận hành, hệ thống monitoring hoặc alert manager độc lập.

## Kiểm thử health check

Kiểm thử phải xác minh endpoint không gọi Slack trực tiếp và sự cố Slack không làm pod restart ngoài ý muốn:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| JVM hoạt động, DB khỏe, Slack khỏe | Liveness và readiness UP; Slack snapshot UP |
| Slack `auth.test` timeout | Slack health DOWN/UNKNOWN theo policy; liveness vẫn UP |
| Slack trả `invalid_auth` | Ghi category AUTH; route installation cần reauth; không lộ token |
| Slack trả `429` | Probe được hoãn theo `Retry-After`; không retry liên tục |
| Slack `5xx` | Snapshot lỗi hoặc stale; app vẫn có thể nhận outbox |
| Database outbox down | Readiness DOWN nếu không thể nhận và lưu bền vững; liveness vẫn UP |
| Broker down | Readiness theo vai trò consumer và kiến trúc buffer |
| Snapshot chưa tồn tại | Slack health UNKNOWN; endpoint trả nhanh |
| Snapshot quá cũ | Slack health UNKNOWN/stale; không tự gọi Slack trong health request |
| Nhiều request readiness đồng thời | Không tạo thêm Slack API calls |
| Nhiều probe tick chồng lấn | Atomic guard hoặc scheduler không cho overlap trong instance |
| Nhiều replica | Tổng probe rate nằm trong budget; có jitter/coordination khi cần |
| Một workspace bị revoke | Chỉ route/installation đó bị ảnh hưởng; tenant khác vẫn chạy |
| Incoming Webhook canary | Chỉ gửi tới channel test, theo cadence giới hạn và không mention |
| Health endpoint truy cập ngoài mạng quản trị | Không lộ details, credential hoặc tenant metadata |

Unit test cho `HealthIndicator` dùng clock giả để kiểm tra snapshot mới, stale, success và failure. Test scheduler dùng mock probe client để xác minh timeout, backoff và không overlap. Integration test Spring Boot kiểm tra `/actuator/health/liveness`, `/readiness` và `/slack` trả đúng status group. Kubernetes test/staging cần xác nhận startup probe không restart app chậm và Slack outage không làm tất cả pod bị loại khỏi Service.

## Checklist trước khi triển khai

- [ ] Liveness chỉ kiểm tra tình trạng process và lỗi nội bộ không thể phục hồi.
- [ ] Readiness phản ánh khả năng nhận và lưu công việc theo hợp đồng dịch vụ.
- [ ] Startup probe có ngân sách phù hợp với thời gian khởi động thực tế.
- [ ] Slack dependency được theo dõi riêng, không gọi Slack trên từng health request.
- [ ] `auth.test` có timeout, cadence, jitter và concurrency limit.
- [ ] Incoming Webhook chỉ được kiểm tra bằng delivery/canary có chủ đích, không dùng ping giả.
- [ ] Snapshot có timestamp và stale policy rõ ràng.
- [ ] Một workspace lỗi không làm service đa workspace mất readiness toàn bộ.
- [ ] Health endpoint không lộ token, webhook URL, raw error hoặc tenant metadata.
- [ ] `429`, `5xx`, timeout và circuit breaker có chính sách riêng.
- [ ] Backlog và oldest pending age được giám sát.
- [ ] Có kênh cảnh báo dự phòng khi Slack không khả dụng.

## Nguyên tắc triển khai

- Tách liveness, readiness và startup theo đúng câu hỏi mà từng probe cần trả lời.
- Không đưa Slack vào liveness; với outbox bền vững, thường không đưa Slack vào readiness.
- Đưa database/broker vào readiness khi chúng là dependency bắt buộc để nhận hoặc lưu công việc.
- Kiểm tra Slack theo lịch có giới hạn; health endpoint chỉ đọc snapshot đã cache.
- Dùng `auth.test` để kiểm tra token/auth context, không coi nó là bằng chứng gửi được mọi channel.
- Với Incoming Webhooks, dùng canary tới channel test hoặc quan sát delivery thực tế; không tạo message trong mỗi probe.
- Áp dụng timeout, jitter, concurrency limit, cache freshness và backoff.
- Với nhiều workspace, probe theo sampling/lịch so le và cách ly lỗi theo installation.
- Không trả credential hoặc dữ liệu nội bộ trong Actuator details.
- Theo dõi probe, delivery, rate limit và backlog; có kênh alert độc lập Slack.
- Kiểm thử outage, stale snapshot, nhiều replica và Kubernetes probe behavior.

Health check của ứng dụng và kiểm tra phụ thuộc Slack có giới hạn giúp phân biệt process khỏe với dịch vụ Slack đang gặp sự cố. Khi liveness/readiness phản ánh đúng khả năng của ứng dụng, còn Slack được kiểm tra riêng bằng probe có timeout và cadence thấp, hệ thống Java/Spring tránh được restart dây chuyền, probe storm và việc nhầm một workspace lỗi thành toàn bộ dịch vụ ngừng hoạt động.
