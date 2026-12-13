# Tương tác báo lỗi do acknowledgment chậm hoặc cấu hình Request URL

Khi người dùng bấm button trong Slack và thấy “Something went wrong”, khi Slack báo không xác minh được Request URL, hoặc khi Events API liên tục retry, nguyên nhân thường nằm ở một trong hai nhóm: endpoint không nhận được request đúng cách hoặc ứng dụng không phản hồi trong thời hạn yêu cầu.

Một request có thể đến đúng Spring Boot service nhưng vẫn thất bại vì reverse proxy chuyển sai path, TLS certificate không hợp lệ, middleware redirect sang trang đăng nhập, signature verification dùng sai Signing Secret, hoặc handler làm quá nhiều việc trước khi ACK. Ngược lại, endpoint có thể trả HTTP 200 nhanh nhưng trả sai challenge hoặc ACK trước khi lưu event bền vững, khiến Slack không chấp nhận cấu hình hoặc ứng dụng mất dữ liệu.

Bài học này hướng dẫn chẩn đoán và khắc phục lỗi tương tác do ACK chậm hoặc cấu hình Request URL cho hệ thống Slack notification Java/Spring. Nội dung bao gồm Events API, Interactivity, slash commands, URL verification challenge, proxy/TLS, signature, retry, đo ACK latency, xử lý bất đồng bộ và quy trình chuyển Request URL an toàn giữa các môi trường.

## 1. Nhận diện đúng triệu chứng trước khi sửa

Không phải mọi lỗi “Slack không gọi được app” đều có cùng nguyên nhân. Hãy bắt đầu bằng việc xác định lỗi xảy ra ở bước nào.

| Triệu chứng | Vùng cần kiểm tra đầu tiên |
|---|---|
| Slack không xác minh được Events API Request URL | HTTPS, DNS, route, challenge response |
| Bấm button và Slack báo thao tác thất bại | Interactivity Request URL, ACK deadline, response body |
| Slash command quay vòng hoặc báo lỗi | Request URL của command, form parser, ACK |
| Events API nhận cùng event nhiều lần | HTTP status, timeout, retry headers, idempotency |
| Request đến proxy nhưng không tới Spring | Routing, upstream, firewall, ingress |
| Spring trả 401/403 | Signing Secret, raw body, auth middleware, WAF |
| Spring trả 404/405 | Path, HTTP method, context path, deployment |
| Spring trả 413 | Body-size limit ở proxy hoặc server |
| Signature chỉ lỗi sau khi đưa qua proxy | Body/header bị thay đổi hoặc clock lệch |
| Slack nhận 200 nhưng nghiệp vụ không chạy | Event parsing, durable receipt, queue/outbox, worker |

Ghi lại thời điểm, loại endpoint, HTTP status, request ID và correlation ID trước khi thay đổi cấu hình. Nếu chỉ nhìn thông báo trên giao diện Slack, rất dễ sửa nhầm lớp.

## 2. Phân biệt ba loại Request URL

Slack app có thể có nhiều URL nhận request độc lập. Việc cấu hình đúng một URL không tự động cấu hình các URL còn lại.

| Slack app settings | Request URL nhận | Payload chính |
|---|---|---|
| Event Subscriptions | Events API endpoint | JSON event callback và URL verification |
| Interactivity & Shortcuts | Interactivity endpoint | Form-urlencoded có trường payload |
| Slash Commands | URL cấu hình cho từng command | Form-urlencoded chứa command, text, user, channel |

Ví dụ ứng dụng Spring có thể dùng:

~~~text
https://notify.example.com/slack/events
https://notify.example.com/slack/interactions
https://notify.example.com/slack/commands/deploy
~~~

Các URL trên là ví dụ. Chúng phải trỏ tới đúng host, path và môi trường đang chạy.

Đừng cấu hình cả ba loại vào một URL rồi giả định controller tự hiểu mọi payload. Có thể dùng chung host và service, nhưng nên có route riêng để kiểm tra content type, signature, schema, ACK response và metrics theo loại request.

### 2.1. Kiểm tra đúng Slack app và môi trường

Một tổ chức thường có app development, staging và production. Mỗi app có Signing Secret, token, scopes và Request URL riêng.

Kiểm tra:

- Bạn đang mở đúng Slack app trong dashboard.
- Workspace test đang cài đúng app test.
- Request URL trỏ tới host của môi trường tương ứng.
- Spring service dùng Signing Secret của chính app đó.
- Không lấy Signing Secret production để xác minh request của app staging.
- Event subscriptions và interactive features đã được bật trong app settings.
- Nếu thay đổi bot/user scopes, installation đã được cập nhật theo quy trình OAuth phù hợp.

Một endpoint production có thể hoạt động hoàn toàn bình thường trong khi app staging vẫn trỏ tới host cũ. Luôn đối chiếu app ID, workspace ID và environment key trong log an toàn.

## 3. Events API URL verification challenge

Khi cấu hình Events API Request URL, Slack gửi một request xác minh chứa challenge. Endpoint cần trả lại challenge theo response format Slack yêu cầu.

Payload rút gọn:

~~~json
{
  "type": "url_verification",
  "challenge": "sample-challenge-value"
}
~~~

Response JSON:

~~~json
{
  "challenge": "sample-challenge-value"
}
~~~

Điểm cần kiểm tra:

1. Request tới đúng Events API path.
2. Endpoint chấp nhận POST và content type JSON.
3. Request signature được xác minh trên raw body trước khi xử lý payload.
4. Ứng dụng nhận diện type là url_verification.
5. Response trả challenge đúng giá trị và đúng JSON shape.
6. Response hoàn tất nhanh, không đợi database hoặc worker.
7. Không redirect sang login page hoặc một hostname khác.

URL verification challenge thuộc Events API. Không chờ cùng loại challenge này ở Interactivity Request URL hoặc Slash Commands URL; các tính năng đó có cơ chế kiểm tra và request payload riêng.

Không hard-code challenge hoặc trả một chuỗi cố định. Phải echo giá trị nhận được sau khi xác minh request.

### 3.1. Controller xử lý challenge và event callback

Ví dụ Spring controller rút gọn:

~~~java
@RestController
@RequestMapping("/slack")
public class SlackEventsController {
    private final SlackSignatureVerifier verifier;
    private final ObjectMapper objectMapper;
    private final SlackEventIntake eventIntake;

    public SlackEventsController(
            SlackSignatureVerifier verifier,
            ObjectMapper objectMapper,
            SlackEventIntake eventIntake
    ) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.eventIntake = eventIntake;
    }

    @PostMapping(
        value = "/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> receive(
            @RequestHeader("X-Slack-Request-Timestamp")
            String timestamp,
            @RequestHeader("X-Slack-Signature")
            String signature,
            @RequestBody byte[] rawBody
    ) throws IOException {
        if (!verifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        JsonNode payload = objectMapper.readTree(rawBody);
        String type = payload.path("type").asText();

        if ("url_verification".equals(type)) {
            String challenge = payload.path("challenge").asText(null);
            if (challenge == null || challenge.isBlank()) {
                return ResponseEntity.badRequest().build();
            }
            return ResponseEntity.ok(Map.of("challenge", challenge));
        }

        if ("event_callback".equals(type)) {
            eventIntake.persistIfNew(payload);
            return ResponseEntity.ok().build();
        }

        return ResponseEntity.ok().build();
    }
}
~~~

Đây là ví dụ cấu trúc, cần bổ sung body limit, schema validation, exception handling và durable transaction. Phương thức persistIfNew phải ghi receipt/outbox bền vững hoặc xác định event là duplicate trước khi trả 2xx. Không thực hiện business handler dài trong controller.

## 4. ACK là gì và vì sao Slack giới hạn thời gian?

ACK (acknowledgment) là phản hồi cho Slack biết ứng dụng đã nhận và xử lý request ở mức giao thức.

Nhiều loại request như Events API, interactive components và slash commands cần được phản hồi trong khoảng 3 giây. Nếu handler chạy quá lâu, Slack có thể coi request không được xử lý đúng hạn. Tùy loại request, người dùng có thể thấy lỗi trên client hoặc Slack có thể retry delivery.

ACK không có nghĩa toàn bộ nghiệp vụ đã hoàn tất. Với hệ thống xử lý bất đồng bộ, ACK xác nhận event/action đã được lưu nhận an toàn; worker sẽ thực hiện nghiệp vụ sau.

Phân biệt:

| Request | ACK thành công có nghĩa |
|---|---|
| Events API event_callback | Event đã được nhận bền vững hoặc đã được nhận trước đó |
| Events API url_verification | Challenge được trả đúng |
| Button/block action | Interaction được xác nhận và response UI cần thiết đã được gửi |
| Slash command | Command được tiếp nhận; có thể trả response ngắn hoặc xác nhận xử lý |
| View submission | Form được chấp nhận hoặc trả lỗi validation theo interaction protocol |

Không trả 200 ngay khi request vừa vào socket nếu ứng dụng chưa lưu event và có thể mất dữ liệu khi process crash. Ngược lại, không đợi gửi Slack message tiếp theo, gọi API nghiệp vụ hoặc chạy truy vấn dài rồi mới ACK.

## 5. Vì sao ACK bị chậm?

Các nguyên nhân thường gặp:

- Controller gọi trực tiếp service nghiệp vụ đồng bộ.
- Handler gọi Slack Web API để gửi message trước khi ACK interaction.
- Truy vấn database chậm hoặc connection pool cạn.
- Worker queue bị đầy nhưng ingress vẫn chờ worker xử lý xong.
- DNS lookup hoặc outbound HTTP call bị treo.
- Thread servlet bị block bởi code đồng bộ hoặc lock.
- JSON parsing quá lớn hoặc validation tốn CPU.
- Logging đồng bộ ghi payload lớn.
- JVM pause do garbage collection hoặc memory pressure.
- Reverse proxy buffering hoặc upstream timeout.
- Một dependency nội bộ đang chậm làm request bị giữ lại.
- Nhiều request đồng thời tranh cùng một lock hoặc transaction.

Đừng tăng timeout lên 30 hoặc 60 giây để che lỗi. Slack vẫn chờ ACK trong thời hạn ngắn; timeout dài chỉ khiến thread và connection bị giữ lâu hơn.

## 6. Pipeline ACK nhanh và xử lý bất đồng bộ

Một luồng ingress phù hợp:

~~~text
Slack HTTP request
       |
       v
Proxy body/time limit
       |
       v
Verify timestamp + signature
       |
       v
Parse minimal envelope
       |
       v
Resolve app/workspace
       |
       v
Persist event receipt + outbox
       |
       v
Return ACK / 2xx
       |
       v
Async worker
       |
       v
Authorize and execute business logic
       |
       v
Send follow-up through Slack sender
~~~

Phần đồng bộ chỉ nên thực hiện công việc cần thiết để xác thực, định danh và lưu nhận request. Worker xử lý logic dài sau khi ACK.

Với Events API, transaction nên ghi event receipt và outbox job cùng nhau. Nếu event_id đã tồn tại, đánh dấu duplicate và ACK mà không tạo side effect lần nữa.

Với interaction, ghi interaction receipt và command/outbox theo business idempotency key. Nếu button được bấm hai lần, lần thứ hai không được đóng incident hoặc tạo escalation lần nữa.

Nếu database không ghi được receipt và không có durable queue khác, không ACK thành công rồi bỏ request. Trả lỗi để request có thể được gửi lại theo semantics của Slack, đồng thời ghi metric lỗi persistence.

### 6.1. Ví dụ intake service

~~~java
@Service
public class SlackEventIntake {
    private final SlackEventReceiptRepository receipts;
    private final SlackOutboxRepository outbox;

    @Transactional
    public void persistIfNew(JsonNode payload) {
        String eventId = payload.path("event_id").asText();

        if (eventId == null || eventId.isBlank()) {
            throw new InvalidSlackEventException();
        }

        boolean inserted = receipts.insertIfAbsent(
            eventId,
            payload.path("team_id").asText(),
            "RECEIVED"
        );

        if (!inserted) {
            return;
        }

        outbox.save(SlackOutboxJob.from(payload));
    }
}
~~~

insertIfAbsent cần được bảo vệ bằng unique constraint hoặc câu lệnh insert nguyên tử. Không chỉ dùng exists rồi insert vì hai request đồng thời có thể cùng vượt qua bước kiểm tra.

Không lưu raw payload chứa dữ liệu nhạy cảm nếu không cần. Nếu cần giữ payload để worker xử lý, áp dụng retention, encryption và quyền đọc phù hợp.

## 7. ACK response của từng loại interaction

Không phải mọi interaction đều nên trả cùng một body.

### 7.1. Button và block action

Với action thông thường, ứng dụng có thể ACK nhanh bằng response rỗng hoặc response phù hợp theo Slack interaction protocol, sau đó xử lý nghiệp vụ bất đồng bộ và cập nhật message bằng Web API.

Không đợi worker hoàn thành việc đóng incident mới ACK button. Nếu cần phản hồi tức thì, có thể ACK bằng một response ngắn như “Đã nhận yêu cầu; đang xử lý”, rồi worker cập nhật trạng thái thật sau.

### 7.2. Slash command

Slash command cần được ACK trong thời hạn yêu cầu. Có thể trả một response ngắn, ephemeral hoặc xác nhận đã nhận lệnh. Không chạy deployment, migration hoặc truy vấn hệ thống kéo dài trong request thread.

Nếu command khởi chạy công việc dài, tạo job có idempotency key, ACK ngay sau khi lưu job và gửi cập nhật sau qua response mechanism hoặc Web API phù hợp.

### 7.3. View submission và modal

View submission có thể cần trả lỗi validation hoặc response action để cập nhật/đóng modal. Nếu chỉ trả HTTP 200 rỗng khi Slack đang chờ response action, giao diện có thể không chuyển trạng thái như mong đợi.

Xử lý validation tối thiểu đồng bộ để trả đúng response cho modal. Các bước lưu dữ liệu hoặc workflow dài có thể chạy async sau khi đã xác nhận submission hợp lệ.

### 7.4. Mở modal từ interaction

Một số thao tác mở modal cần dùng trigger_id trong thời gian ngắn. Nếu interaction yêu cầu mở modal, gọi phương thức mở modal theo đúng flow của Slack và SDK trước khi trigger_id hết hạn; đồng thời đảm bảo request được ACK đúng hạn. Không đẩy toàn bộ thao tác cần trigger_id vào queue rồi kỳ vọng worker có thể sử dụng trigger_id sau đó.

API cụ thể và response shape phụ thuộc loại interaction và phiên bản SDK; hãy kiểm tra tài liệu method tương ứng.

## 8. Bolt for Java và ACK trong handler

Nếu dùng Bolt for Java, framework cung cấp abstraction cho request, context và ACK. Dùng cơ chế ACK của đúng phiên bản SDK thay vì tự tạo response không đúng protocol.

Ví dụ minh họa ý tưởng:

~~~java
app.blockAction("ack_incident", (req, ctx) -> {
    SlackInteraction interaction = mapInteraction(req);

    interactionIntake.persistIfNew(interaction);

    return ctx.ack();
});
~~~

Đây là pseudocode định hướng; chữ ký handler và kiểu response cần đối chiếu phiên bản Bolt for Java đang dùng. Không giả định mọi loại handler đều dùng cùng một overload ACK.

Với thao tác cần response body hoặc modal validation, truyền response phù hợp cho ACK thay vì luôn dùng ACK rỗng. Đưa logic nghiệp vụ dài sang service/worker sau khi interaction đã được lưu.

Nếu dùng Java Slack SDK Web API mà không dùng Bolt, controller phải tự đảm nhiệm response code, response body, signature verification, idempotency và timeout.

## 9. Kiểm tra Request URL từ ngoài vào trong

Khi Slack không gọi được endpoint, kiểm tra theo thứ tự để tìm lớp đầu tiên bị lỗi.

### Bước 1: Hostname và DNS

- Hostname trong Slack app settings có đúng môi trường không?
- DNS A/AAAA có trỏ tới load balancer/ingress hiện hành không?
- Có record cũ trỏ tới IP đã ngừng hoạt động không?
- DNS có phân giải khác nhau giữa IPv4 và IPv6 không?
- Hostname có truy cập được từ Internet công khai không?

Một endpoint chỉ truy cập được trong VPN hoặc private network sẽ không phù hợp làm public Slack Request URL, trừ khi kiến trúc kết nối được thiết kế riêng để Slack có thể truy cập.

### Bước 2: TLS certificate

- Certificate còn hạn không?
- SAN có chứa đúng hostname không?
- Certificate chain có đầy đủ intermediate không?
- TLS handshake có thành công không?
- Load balancer có phục vụ đúng certificate theo SNI không?
- Có proxy TLS inspection hoặc certificate substitution không?

Dùng công cụ kiểm tra TLS từ một máy ngoài mạng nội bộ. Không gửi Signing Secret hoặc bot token trong lệnh kiểm tra TLS.

### Bước 3: HTTP path và method

- Path trong Slack settings có đúng mapping của controller không?
- Reverse proxy có strip hoặc thêm prefix không?
- Spring context path có trùng cấu hình không?
- Endpoint có nhận POST không?
- Có redirect 301/302 tới path khác hoặc login page không?
- Có WAF/API gateway chặn request body hoặc header Slack không?

### Bước 4: Response

- Status code là gì?
- Response có hoàn tất trong thời hạn không?
- Content-Type có đúng không?
- Events API challenge có được echo chính xác không?
- Có exception xảy ra sau khi response đã commit không?
- Proxy có thay response body hoặc trả trang HTML lỗi không?

### Bước 5: Ứng dụng

- Request có vào đúng controller không?
- Signature verifier có chạy không?
- Signing Secret có thuộc đúng Slack app không?
- Parser có nhận đúng JSON/form-urlencoded không?
- Receipt/outbox có được lưu không?
- Worker có nhận job không?

Đừng chỉ kiểm tra health endpoint rồi kết luận Request URL hoạt động. Health check chứng minh service sống; nó không chứng minh Slack route, signature, challenge hoặc ACK response đúng.

## 10. Kiểm tra reverse proxy và TLS termination

Một proxy có thể nhận request nhưng chuyển tới sai upstream hoặc sửa body/header.

Ví dụ lỗi thường gặp:

| Cấu hình lỗi | Triệu chứng |
|---|---|
| Proxy strip /slack nhưng controller vẫn map /slack/events | 404 |
| Proxy thêm prefix hai lần | 404 |
| Chỉ cho GET, không cho POST | 405 |
| Auth middleware redirect tới login | 302 hoặc HTML response |
| WAF chặn header X-Slack-Signature | Signature verification fail |
| Middleware parse/re-serialize JSON | Signature mismatch |
| Request body buffering không giới hạn | Memory pressure |
| Upstream timeout quá ngắn | 502/504 |
| Backend có thể truy cập trực tiếp từ Internet | Proxy trust boundary bị bypass |

Trong log proxy, ghi path, method, upstream status, request time, upstream response time và request ID. Không ghi raw body, signature hoặc credential.

Đối với signature verification, proxy phải giữ nguyên byte body. Nếu dùng middleware nén/giải nén hoặc chuyển charset, kiểm tra thứ tự middleware và đảm bảo ứng dụng nhận được đúng raw body Slack đã ký.

## 11. Signature verification lỗi sau khi đổi URL

Khi chuyển Request URL từ môi trường cũ sang mới, một số lỗi phổ biến:

- App settings trỏ tới app khác với Signing Secret đang inject.
- Secret manager chưa cập nhật secret cho deployment mới.
- Một pod cũ vẫn chạy secret cũ.
- Header signature bị proxy/WAF xóa.
- Raw body bị thay đổi bởi request wrapper.
- Máy chủ lệch thời gian quá lớn.
- Endpoint parse form trước khi xác minh signature.
- Chỉ xác minh JSON nhưng Interactivity gửi form-urlencoded.

Để chẩn đoán, ghi reason code như missing_signature_header, timestamp_out_of_window, signature_mismatch hoặc secret_not_configured mà không ghi signature hoặc secret.

Nếu chạy nhiều pod, kiểm tra secret version và deployment version theo từng instance. Không in giá trị secret để so sánh; so sánh secret reference/version hoặc fingerprint được quản lý an toàn.

## 12. HTTP status và cách diễn giải

| Status | Khả năng thường gặp | Việc cần làm |
|---|---|---|
| 200 | Request được ACK ở HTTP layer | Vẫn kiểm tra challenge, response body và durable intake |
| 301/302 | Redirect URL, login hoặc canonical host | Cấu hình Request URL trực tiếp tới HTTPS endpoint cuối |
| 400 | Body/schema sai, challenge thiếu, form parse lỗi | Kiểm tra content type và payload |
| 401 | Signature không hợp lệ hoặc thiếu | Kiểm tra Signing Secret, raw body, header, clock |
| 403 | WAF hoặc policy từ chối | Kiểm tra edge policy và authorization |
| 404 | Sai path hoặc deployment mapping | So khớp Slack URL, proxy rewrite và controller |
| 405 | Method không được phép | Bật POST cho đúng endpoint |
| 413 | Body vượt giới hạn | Điều chỉnh limit theo payload hợp lệ, không bỏ giới hạn |
| 415 | Content type không được hỗ trợ | Tách JSON và form-urlencoded đúng endpoint |
| 429 | Rate limiter hoặc gateway throttling | Điều chỉnh quota/backpressure và policy retry |
| 500 | Exception trong controller/service | Tìm stack trace đã redact và correlation ID |
| 502/503/504 | Proxy/upstream/service quá tải hoặc timeout | Kiểm tra upstream health, pool, timeout, deployment |

HTTP 200 không tự chứng minh nghiệp vụ đã hoàn tất. Với Events API, Slack cần được ACK đúng hạn; ứng dụng phải đảm bảo event đã được lưu bền vững. Với interaction, response body có thể ảnh hưởng trực tiếp tới UI.

## 13. Phân biệt retry của Events API với lỗi interaction

Events API có cơ chế retry khi Slack không nhận được ACK thành công. Request retry có thể mang header:

- X-Slack-Retry-Num
- X-Slack-Retry-Reason

Ghi nhận các header này để xác định request là lần giao lại và nguyên nhân retry. Vẫn dùng event_id làm khóa idempotency; không tạo khóa mới cho mỗi retry.

Interactive component hoặc slash command có thể hiển thị lỗi cho người dùng khi ACK quá chậm hoặc response không hợp lệ. Không giả định chúng có retry schedule giống Events API. Hãy chẩn đoán theo request type và log của endpoint tương ứng.

Một số lỗi Events API có thể tạo nhiều lần giao event dù business worker đã xử lý xong. Receipt unique constraint giúp ACK retry mà không chạy side effect lần nữa.

## 14. Đo ACK latency thay vì đo tổng thời gian xử lý

Tách thời gian request thành các mốc:

~~~text
t0: request accepted by proxy
t1: request entered Spring
t2: signature verification completed
t3: minimal parsing + workspace resolve completed
t4: receipt/outbox persisted
t5: ACK written
t6: async worker started
t7: business processing completed
t8: follow-up message sent
~~~

ACK latency là khoảng t5 - t1 (hoặc t5 - t0 nếu đo end-to-end qua proxy). Tổng business latency là t7 - t1. Hai chỉ số này không nên gộp thành một metric.

Metric gợi ý:

| Metric | Mục đích |
|---|---|
| slack_request_received_total | Tổng request theo endpoint type |
| slack_request_ack_latency_seconds | Thời gian từ ingress tới ACK |
| slack_request_ack_timeout_risk_total | Request gần hoặc vượt deadline |
| slack_request_signature_failure_total | Lỗi signature |
| slack_request_url_challenge_total | URL verification challenge |
| slack_request_retry_total | Events API retry delivery |
| slack_request_persistence_latency_seconds | Thời gian lưu receipt/outbox |
| slack_outbox_queue_age_seconds | Tuổi job chờ xử lý |
| slack_interaction_ack_error_total | ACK interaction lỗi |
| slack_worker_processing_seconds | Thời gian business handler |

Theo dõi p50, p95, p99 và max. Nếu p99 tiến gần 3 giây, xử lý như một vấn đề sắp xảy ra ngay cả khi trung bình vẫn thấp.

## 15. Logging có ích mà không lộ dữ liệu

Log nên có:

- Request ID và correlation ID.
- Endpoint type: events, interactivity hoặc command.
- Slack app ID và workspace ID đã xác minh.
- HTTP status và response latency.
- Signature verification result/reason code.
- Event ID hoặc interaction receipt ID.
- Retry number/reason nếu có.
- Receipt/outbox persistence result.
- ACK timestamp và worker start timestamp.

Không log:

- Signing Secret.
- Bot/user/app-level token.
- Incoming Webhook URL.
- Authorization header.
- Raw request body đầy đủ.
- response_url đầy đủ.
- Nội dung private message hoặc dữ liệu cá nhân không cần thiết.

Nếu cần đối chiếu request qua proxy và Spring, truyền một request ID do proxy tạo hoặc correlation ID nội bộ. Không dùng giá trị do client tùy ý gửi làm correlation identity nếu nó có thể chứa dữ liệu độc hại.

## 16. Cấu hình endpoint và controller trong Spring

Nên tách controller theo loại request:

~~~java
@RestController
@RequestMapping("/slack")
public class SlackEndpointController {

    @PostMapping(
        value = "/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> events(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature
    ) {
        // Verify signature, handle url_verification,
        // persist event receipt/outbox, then ACK.
        return ResponseEntity.ok().build();
    }

    @PostMapping(
        value = "/interactions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<?> interactions(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature
    ) {
        // Verify raw form body before decoding payload.
        // Persist interaction and return protocol-appropriate ACK.
        return ResponseEntity.ok().build();
    }

    @PostMapping(
        value = "/commands/deploy",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<?> deployCommand(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature
    ) {
        // Verify, parse command, authorize, persist job, ACK quickly.
        return ResponseEntity.ok().build();
    }
}
~~~

Đây là skeleton minh họa. Với form-urlencoded, dùng raw byte body để xác minh signature trước khi decode. Không bind trực tiếp @RequestParam trước verifier nếu framework đã parse body và làm mất raw representation cần thiết.

Nếu dùng Servlet filter hoặc request wrapper, kiểm tra body có thể được đọc lại đúng một lần sau signature verification. Giới hạn body phải được thực thi trước khi đọc toàn bộ vào memory.

## 17. Quy trình chẩn đoán khi Slack không xác minh Request URL

Thực hiện tuần tự:

1. Mở đúng Slack app và đúng phần cấu hình Event Subscriptions.
2. Sao chép Request URL đang lưu và so sánh với endpoint đã deploy.
3. Kiểm tra DNS và TLS từ mạng ngoài.
4. Xem access log ở load balancer: Slack request có tới edge không?
5. Xem upstream log: proxy có chuyển đúng method/path không?
6. Xem Spring log: request có tới đúng controller không?
7. Kiểm tra signature header có còn nguyên không.
8. Kiểm tra Signing Secret của đúng app/environment.
9. Kiểm tra raw body được giữ nguyên.
10. Xác minh controller trả JSON challenge đúng giá trị.
11. Kiểm tra response status, Content-Type và latency.
12. Sau khi pass, lưu cấu hình và gửi một event test có kiểm soát.

Nếu request không tới edge, điều tra DNS, firewall, certificate hoặc public reachability. Nếu tới edge nhưng không tới Spring, điều tra proxy/upstream. Nếu tới controller nhưng signature fail, kiểm tra secret, body và header. Nếu signature pass nhưng Slack vẫn không xác minh, kiểm tra challenge response shape và status.

## 18. Quy trình chẩn đoán interaction báo lỗi khi bấm button

Khi người dùng bấm button:

1. Xác nhận Interactivity đã bật trong Slack app settings.
2. Kiểm tra Interactivity Request URL đang trỏ đúng /slack/interactions.
3. Tìm request trong proxy log theo thời điểm click.
4. Xác nhận POST tới đúng Spring controller.
5. Kiểm tra signature trên raw form-urlencoded body.
6. Kiểm tra parser lấy được trường payload.
7. Đo thời gian tới ACK.
8. Xác nhận response body đúng loại action.
9. Kiểm tra authorization và business worker sau ACK.
10. Nếu UI đã nhận ACK nhưng nghiệp vụ không chạy, kiểm tra receipt/outbox và worker.

Nếu không có request ở proxy, kiểm tra Slack app settings và network. Nếu proxy có request nhưng controller không thấy, kiểm tra route. Nếu controller nhận request nhưng ACK chậm, tách synchronous work. Nếu ACK nhanh nhưng modal/button state sai, kiểm tra response body theo interaction type.

## 19. Chuyển Request URL giữa môi trường hoặc phiên bản

Khi di chuyển từ host cũ sang host mới, không đổi URL trước khi endpoint mới sẵn sàng.

Quy trình an toàn:

1. Deploy endpoint mới và health check riêng.
2. Xác minh DNS, TLS, path, POST và body limit.
3. Kiểm thử signature bằng fixture của app test.
4. Kiểm thử URL verification challenge với Slack app test.
5. Kiểm thử Interactivity và slash command tương ứng.
6. Kiểm tra ACK latency và persistence.
7. Cập nhật Request URL trong Slack app settings của đúng môi trường.
8. Xác nhận Slack verification hoặc smoke test thành công.
9. Theo dõi proxy/application log và retry metrics.
10. Giữ endpoint cũ trong thời gian rollback đã định.
11. Chỉ gỡ route cũ khi không còn request hợp lệ và rollback window kết thúc.

Không chuyển app production sang host staging để thử. Mỗi môi trường cần app, Signing Secret, token, workspace installation và destination riêng.

### 19.1. Version hóa endpoint

Có thể dùng path versioned:

~~~text
/slack/v1/events
/slack/v1/interactions
/slack/v1/commands/deploy
~~~

Khi thay đổi parser hoặc contract, triển khai route mới song song nếu cần tương thích. Không thay đổi semantics của endpoint đang nhận request mà chưa xác minh app settings và consumer.

Không để hai route cùng xử lý một request rồi tạo hai receipt hoặc hai side effect. Nếu proxy giữ route cũ trong giai đoạn migration, cả hai route cần chia sẻ idempotency store hoặc một route chỉ forward có kiểm soát.

## 20. Kiểm thử ACK chậm và Request URL sai

Một bộ test cần tái hiện cả lỗi endpoint lẫn lỗi xử lý:

| Tình huống | Cách tạo | Kết quả mong đợi |
|---|---|---|
| Challenge đúng | URL verification payload hợp lệ | Echo challenge JSON nhanh |
| Challenge thiếu | Payload thiếu challenge | 400, không trả challenge giả |
| Sai Request URL path | Cấu hình path không có controller | 404, phát hiện ở smoke test |
| POST bị chặn | Proxy chỉ cho GET | 405, cấu hình lại method |
| Redirect login | Security middleware redirect | Test phát hiện 302 |
| TLS certificate sai | Cert hết hạn/hostname lệch trên staging | TLS check fail |
| Signing Secret sai | Dùng secret app khác | 401, không side effect |
| Proxy sửa body | Thay whitespace/encoding | Signature mismatch |
| DB chậm | Giả lập persistence latency | ACK latency metric tăng |
| Worker chậm | Delay business handler | ACK vẫn nhanh sau durable persist |
| DB không ghi được | Lỗi transaction | Không ACK thành công nếu chưa persist |
| Event retry | Gửi lại cùng event_id | ACK duplicate, không tạo job thứ hai |
| Interaction double-click | Gửi cùng business action hai lần | Chỉ một side effect |
| Modal validation | Gửi view submission lỗi | Trả lỗi validation đúng protocol |
| Button action | Gửi action hợp lệ | ACK nhanh, worker xử lý sau |
| Queue đầy | Chặn khả năng enqueue | Backpressure, không âm thầm drop |
| Header bị strip | Proxy bỏ X-Slack-Signature | Request bị từ chối và có reason code |

Dùng mock clock, mock database và controllable executor để test timeout. Không cố tình làm chậm production endpoint hoặc gửi payload giả liên tục vào workspace thật.

## 21. Các lỗi triển khai thường gặp

| Cách làm | Hệ quả | Cách sửa |
|---|---|---|
| Dùng chung một URL nhưng parser chỉ hiểu JSON | Interactivity form bị parse sai | Tách route hoặc parser theo content type |
| Trả 200 trước khi lưu event | Process crash làm mất event | Persist receipt/outbox rồi ACK |
| Đợi business handler xong mới ACK | Slack timeout, interaction lỗi hoặc event retry | Chuyển xử lý dài sang worker |
| Gọi Slack Web API trước ACK | Tăng latency và phụ thuộc outbound API | ACK trước, gửi follow-up async |
| Không xử lý URL verification | Slack không xác minh Events API URL | Echo challenge đúng JSON |
| Mong Interactivity có challenge giống Events API | Chẩn đoán sai | Kiểm tra request thực tế theo feature |
| Dùng Signing Secret sai môi trường | Signature mismatch | Map secret theo app/environment |
| Parse form trước signature | Raw body thay đổi | Verify raw bytes trước parse |
| Redirect Request URL | Slack nhận response không mong đợi | Dùng URL HTTPS cuối cùng trực tiếp |
| Chỉ kiểm tra health endpoint | Route Slack vẫn có thể sai | Chạy challenge và signed smoke test |
| Không dùng event_id idempotency | Retry tạo duplicate | Unique receipt và outbox |
| Tăng timeout để che handler chậm | Connection/thread bị giữ lâu | Đo ACK latency và tách async |

## 22. Checklist trước khi bật Request URL

- [ ] Đúng Slack app và đúng môi trường.
- [ ] Events API, Interactivity và Slash Commands có URL riêng hoặc route phân biệt rõ.
- [ ] URL công khai dùng HTTPS và certificate hợp lệ.
- [ ] DNS trỏ tới load balancer/ingress hiện hành.
- [ ] POST tới đúng path và không redirect.
- [ ] Proxy giữ nguyên raw body và Slack signature headers.
- [ ] Signing Secret đúng app/environment.
- [ ] Events API URL verification echo challenge chính xác.
- [ ] Interactivity và command parser xử lý form-urlencoded.
- [ ] Request body và timeout có giới hạn.
- [ ] Signature verification chạy trước parse và side effect.
- [ ] ACK p95/p99 nằm an toàn dưới deadline.
- [ ] Receipt/outbox được persist trước ACK.
- [ ] Event retry được dedupe bằng event_id.
- [ ] Interaction có idempotency theo business action.
- [ ] Modal/view response đúng interaction protocol.
- [ ] Worker queue có capacity và backpressure.
- [ ] Có proxy log, application log và correlation ID.
- [ ] Có smoke test signed payload ở staging.
- [ ] Có rollback plan khi đổi Request URL.

## 23. Nguyên tắc áp dụng

Khi Slack báo lỗi interaction hoặc không xác minh được Request URL, hãy xác định request dừng ở đâu: DNS/TLS, proxy, route, signature, parser, ACK hay worker. Events API cần trả challenge đúng khi xác minh URL và ACK event callback trong thời hạn. Interactivity và slash commands cần response đúng protocol, thường trong khoảng 3 giây; không chờ business logic dài mới ACK.

Đặt giới hạn request ở proxy và ứng dụng, giữ nguyên raw body để xác minh signature, dùng Signing Secret đúng môi trường và lưu receipt/outbox bền vững trước ACK. Đưa tác vụ dài sang worker, dedupe retry, đo ACK p95/p99 và kiểm thử từng Request URL riêng. Khi chuyển endpoint, triển khai và xác minh URL mới trước, cập nhật Slack app settings sau, rồi giữ đường rollback trong thời gian kiểm soát.

## 24. Tài liệu tham khảo chính thức

- [Slack Events API](https://docs.slack.dev/apis/events-api/)
- [Using HTTP request URLs](https://docs.slack.dev/apis/events-api/using-http-request-urls/)
- [Handling user interaction](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Implementing slash commands](https://docs.slack.dev/interactivity/implementing-slash-commands/)
- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
- [Bolt for Java](https://docs.slack.dev/tools/java-slack-sdk/guides/bolt-basics/)
