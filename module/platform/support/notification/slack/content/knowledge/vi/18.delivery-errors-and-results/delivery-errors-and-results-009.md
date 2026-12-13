# Chuẩn hóa kết quả gửi mà vẫn giữ mã lỗi gốc và thông tin chẩn đoán

Một hệ thống thông báo Slack cần trả lời được ba câu hỏi sau mỗi lần gửi: Slack đã chấp nhận message chưa, nếu thất bại thì vì sao, và lần tiếp theo nên làm gì? Nếu mỗi adapter trả về một kiểu lỗi riêng hoặc chỉ ném exception chung, tầng nghiệp vụ khó quyết định retry, hiển thị trạng thái và đối soát. Ngược lại, nếu chỉ chuyển mọi lỗi thành một enum như FAILED, ứng dụng sẽ mất mã lỗi gốc và dữ liệu cần thiết để tìm nguyên nhân.

Trong module SUPPORT_NOTIFICATION_SLACK, nên chuẩn hóa kết quả gửi ở tầng ứng dụng nhưng vẫn lưu nguyên mã lỗi do Slack hoặc transport trả về. Kết quả chuẩn hóa giúp worker xử lý nhất quán giữa Slack Web API và Incoming Webhooks; thông tin provider gốc giúp đội vận hành tra cứu lỗi cụ thể, phân biệt lỗi quyền, cấu hình, rate limit, lỗi mạng và trường hợp chưa biết Slack đã nhận message hay chưa.

## 1. Vì sao không nên chỉ trả về boolean hoặc exception chung?

Một phương thức kiểu boolean thường chỉ cho biết gửi thành công hay thất bại:

~~~java
boolean send(String channelId, String message);
~~~

Cách này làm mất nhiều thông tin:

- Không phân biệt Slack đã chấp nhận message với request chưa đến được Slack.
- Không biết lỗi do token, scope, channel, payload hay rate limit.
- Không có Retry-After để lên lịch gửi lại đúng thời điểm.
- Không giữ được mã lỗi gốc như channel_not_found hoặc missing_scope.
- Không có channel và ts để tham chiếu message đã gửi thành công.
- Khó phân tích tỷ lệ lỗi theo method, workspace hoặc destination.

Một exception chung như NotificationFailedException cũng không đủ nếu chỉ giữ message văn bản. Message có thể thay đổi theo phiên bản SDK, ngôn ngữ hoặc cách format; nó không phải mã lỗi ổn định để phân loại và thống kê.

Nên tách hai lớp thông tin:

1. **Kết quả chuẩn hóa của ứng dụng:** trạng thái, nhóm lỗi, khả năng retry và hành động tiếp theo.
2. **Thông tin provider gốc:** mã lỗi nguyên văn, HTTP status, header retry, request ID nếu có và các thuộc tính chẩn đoán an toàn.

Không buộc tầng nghiệp vụ phải hiểu mọi mã lỗi của Slack, nhưng cũng không được xóa mất mã đó khi chuyển đổi.

## 2. Phân biệt kết quả gửi với trạng thái xử lý nội bộ

Một response thành công từ Slack cho biết Slack đã chấp nhận thao tác đăng message. Nó không chứng minh người nhận đã nhìn thấy, đọc hoặc xử lý message.

Nên phân biệt kết quả của một lần gọi provider với trạng thái tổng thể của notification:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Kết quả lần gửi | ACCEPTED | Provider xác nhận đã chấp nhận request |
| Kết quả lần gửi | REJECTED | Provider trả về lỗi rõ ràng |
| Kết quả lần gửi | NOT_SENT | Ứng dụng biết request chưa được truyền tới provider |
| Kết quả lần gửi | UNKNOWN | Không xác định được provider đã xử lý request hay chưa |
| Trạng thái notification | PENDING | Đang chờ worker xử lý |
| Trạng thái notification | RETRY | Đã lên lịch thử lại |
| Trạng thái notification | SENT | Slack đã chấp nhận và ứng dụng đã lưu receipt |
| Trạng thái notification | FAILED | Không còn tự động retry; cần sửa nguyên nhân hoặc can thiệp |
| Trạng thái notification | RECONCILE | Cần đối soát vì kết quả gửi chưa xác định |

Một lần gửi có thể có kết quả REJECTED nhưng notification vẫn chuyển sang RETRY nếu lỗi là rate limit. Ngược lại, UNKNOWN không nên tự động được coi là thất bại để retry ngay vì Slack có thể đã đăng message.

Các trạng thái notification là mô hình nội bộ của ứng dụng. Chúng không phải tên trạng thái do Slack trả về.

## 3. Thiết kế mô hình kết quả chuẩn hóa

Có thể bắt đầu bằng enum mô tả outcome và nhóm lỗi:

~~~java
public enum DeliveryOutcome {
    ACCEPTED,
    REJECTED,
    NOT_SENT,
    UNKNOWN
}

public enum DeliveryFailureCategory {
    RATE_LIMITED,
    AUTHENTICATION,
    AUTHORIZATION,
    DESTINATION,
    INVALID_REQUEST,
    TRANSIENT_PROVIDER,
    TRANSPORT,
    UNKNOWN
}

public enum RetryDisposition {
    NEVER,
    AFTER_DELAY,
    RECONCILE_FIRST
}
~~~

Ba enum trả lời ba câu hỏi khác nhau:

- DeliveryOutcome: lần gọi provider kết thúc trong trạng thái nào?
- DeliveryFailureCategory: ứng dụng hiểu lỗi thuộc nhóm nào?
- RetryDisposition: worker nên retry, dừng hay đối soát trước?

Không nên gộp cả ba vào một enum FAILED_RATE_LIMITED, FAILED_AUTH hoặc FAILED_TIMEOUT. Khi số nhóm lỗi tăng, enum tổng hợp sẽ phình ra và trộn lẫn kết quả provider với quyết định vận hành.

Thông tin provider có thể được giữ trong một record riêng:

~~~java
public record ProviderDiagnostic(
        String provider,
        String operation,
        String providerErrorCode,
        Integer httpStatus,
        String retryAfterHeader,
        String providerRequestId,
        Instant observedAt,
        Map<String, String> safeAttributes) {

    public ProviderDiagnostic {
        safeAttributes = safeAttributes == null
                ? Map.of()
                : Map.copyOf(safeAttributes);
    }
}
~~~

providerErrorCode là chuỗi nguyên văn lấy từ response đã parse, ví dụ missing_scope. Không chuyển nó thành enum nội bộ rồi bỏ chuỗi gốc. retryAfterHeader giữ giá trị header gốc để phục vụ đối soát; worker có thể parse thành thời điểm retry riêng.

safeAttributes chỉ chứa thông tin đã được lọc như HTTP method, API method, destination key, SDK version hoặc loại lỗi transport. Không đưa token, webhook URL, header Authorization, cookie hay toàn bộ payload vào map này.

Kết quả hoàn chỉnh có thể được biểu diễn như sau:

~~~java
public record DeliveryResult(
        String eventId,
        DeliveryOutcome outcome,
        DeliveryFailureCategory failureCategory,
        RetryDisposition retryDisposition,
        ProviderDiagnostic diagnostic,
        SlackMessageReference messageReference,
        Instant completedAt,
        String safeSummary) {

    public boolean accepted() {
        return outcome == DeliveryOutcome.ACCEPTED;
    }
}

public record SlackMessageReference(
        String workspaceKey,
        String channelId,
        String messageTs) {
}
~~~

messageReference chỉ có khi provider trả đủ dữ liệu định danh message. Với Slack Web API, có thể lưu channel và ts. Incoming Webhook thường chỉ xác nhận bằng body ok, không trả cặp giá trị này.

safeSummary là mô tả ngắn dành cho log hoặc giao diện vận hành sau khi đã lọc dữ liệu. Nó không thay thế providerErrorCode.

## 4. Giữ nguyên mã lỗi provider, chuẩn hóa nhóm lỗi riêng

Một mã lỗi provider và một nhóm lỗi nội bộ có mục đích khác nhau:

| Provider code / tín hiệu | Nhóm nội bộ | Hành động thường phù hợp |
|---|---|---|
| ratelimited hoặc HTTP 429 | RATE_LIMITED | Chờ theo Retry-After, sau đó retry có giới hạn |
| invalid_auth | AUTHENTICATION | Kiểm tra credential/installation; không retry token cũ liên tục |
| token_revoked | AUTHENTICATION | Chuyển installation sang trạng thái cần ủy quyền lại |
| missing_scope | AUTHORIZATION | Bổ sung scope và cấp quyền lại theo quy trình |
| not_in_channel | DESTINATION | Kiểm tra bot membership và cấu hình channel |
| channel_not_found | DESTINATION | Kiểm tra channel ID, workspace và route |
| invalid_payload hoặc lỗi schema | INVALID_REQUEST | Sửa payload trước khi gửi lại |
| HTTP 5xx | TRANSIENT_PROVIDER hoặc UNKNOWN | Đánh giá khả năng request đã được xử lý trước khi retry |
| Timeout sau khi bắt đầu truyền request | TRANSPORT | Đánh dấu UNKNOWN và đối soát nếu thao tác có thể tạo message |
| Mã lỗi chưa biết | UNKNOWN | Lưu mã nguyên văn, không đoán hành động |

Bảng này là gợi ý phân loại cho ứng dụng, không phải danh sách đầy đủ mọi mã lỗi Slack. Provider có thể bổ sung mã mới hoặc trả lỗi khác theo method và workspace. Khi gặp mã chưa biết, giữ nguyên chuỗi và dùng fallback an toàn thay vì biến nó thành lỗi đã hiểu.

Không xóa khác biệt giữa invalid_auth và token_revoked. Cả hai có thể nằm trong nhóm authentication, nhưng đội vận hành cần mã gốc để xác định credential sai, hết hiệu lực hay đã bị thu hồi.

Tương tự, not_in_channel và channel_not_found đều có thể khiến message không gửi được nhưng nguyên nhân khắc phục khác nhau. Một mã lỗi nội bộ chung DESTINATION không được thay thế thông tin gốc.

## 5. Xử lý response của Slack Web API

Slack Web API thường trả JSON có trường ok. Vì vậy, chỉ nhìn HTTP status là chưa đủ. Ứng dụng phải kiểm tra ok và lấy mã error nếu có.

Ví dụ:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message));

if (response.isOk()) {
    String actualChannel = response.getChannel();
    String messageTs = response.getTs();

    if (actualChannel == null || actualChannel.isBlank()
            || messageTs == null || messageTs.isBlank()) {
        return acceptedWithoutReferenceResult(eventId);
    }

    return acceptedResult(
            eventId,
            new SlackMessageReference(workspaceKey, actualChannel, messageTs));
}

String providerCode = response.getError();

return slackErrorMapper.fromApiError(
        eventId,
        "chat.postMessage",
        providerCode);
~~~

acceptedResult, acceptedWithoutReferenceResult và slackErrorMapper là thành phần nội bộ minh họa. Khi ok=true, hãy lưu channel và ts từ response, giữ ts dưới dạng chuỗi. Nếu response đã xác nhận ok nhưng thiếu trường tham chiếu, giữ outcome ACCEPTED và ghi nhận bất thường thiếu metadata; không đổi thành UNKNOWN vì Slack đã xác nhận chấp nhận thao tác. Không tự tạo timestamp hoặc chỉ lưu channel ID đầu vào như bằng chứng Slack đã tạo message.

Nếu response có ok=false, lấy error nguyên văn và chuyển sang mapper. Ví dụ, mapper có thể phân loại missing_scope thành AUTHORIZATION, nhưng vẫn giữ providerErrorCode="missing_scope" trong kết quả.

HTTP 200 với ok=false là lỗi nghiệp vụ ở cấp Slack API. Đừng biến nó thành thành công chỉ vì transport HTTP trả 200.

### Xử lý exception của Slack Java SDK

Lời gọi SDK có thể ném exception do lỗi mạng, HTTP hoặc quá trình giải mã. Adapter nên dùng một mapper chuyên biệt để lấy thông tin có thể truy cập từ exception theo phiên bản SDK đang dùng:

~~~java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(message));

    return mapSlackResponse(eventId, response);
} catch (IOException exception) {
    return transportFailureMapper.fromIoException(
            eventId,
            "chat.postMessage",
            exception);
} catch (SlackApiException exception) {
    return slackExceptionMapper.fromApiException(
            eventId,
            "chat.postMessage",
            exception);
}
~~~

Mapper cần xác định liệu request chắc chắn chưa được gửi, provider đã trả response lỗi hay kết quả không thể xác định. Không phải mọi IOException đều giống nhau. Lỗi DNS trước khi kết nối có thể cho biết request chưa tới Slack; mất kết nối sau khi body đã được gửi có thể khiến kết quả trở thành UNKNOWN.

Cách trích HTTP status, headers hoặc response body từ SlackApiException phụ thuộc phiên bản SDK. Hãy dùng API thực tế của dependency trong dự án; không parse chuỗi exception.getMessage() để suy ra mã lỗi nếu SDK có response structure rõ ràng hơn.

## 6. Xử lý response của Incoming Webhook

Incoming Webhook có giao thức response khác Web API methods. Khi gửi thành công, Slack thường trả HTTP 200 với body văn bản ok. Adapter cần kiểm tra status và body xác nhận, sau đó chuẩn hóa kết quả.

~~~java
try {
    ResponseEntity<String> response = webClient.post()
            .uri(webhookUri)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(Map.of("text", message))
            .retrieve()
            .toEntity(String.class)
            .block(Duration.ofSeconds(5));

    if (response == null) {
        return unknownWebhookResult(eventId);
    }

    String body = response.getBody() == null
            ? ""
            : response.getBody().trim();

    if (response.getStatusCode().is2xxSuccessful()
            && "ok".equals(body)) {
        return acceptedWebhookResult(eventId);
    }

    return webhookErrorMapper.fromResponse(
            eventId,
            response.getStatusCode().value(),
            body,
            response.getHeaders());
} catch (WebClientResponseException exception) {
    return webhookErrorMapper.fromHttpException(eventId, exception);
} catch (WebClientRequestException exception) {
    return transportFailureMapper.fromWebClientException(
            eventId,
            exception);
}
~~~

Đây là ví dụ đồng bộ để minh họa; trong ứng dụng reactive, compose Mono thay vì gọi block. webhookUri phải lấy từ secret store và không được đưa vào log hoặc exception.

Không giả định body của Incoming Webhook có cấu trúc JSON giống Web API. Một số lỗi webhook có thể trả về văn bản như invalid_payload, no_service, no_active_hooks hoặc action_prohibited. Giữ đúng body/code đã nhận sau khi chuẩn hóa khoảng trắng hợp lý; nếu response chứa dữ liệu bất thường, chỉ lưu phần mã đã nhận diện và một bản tóm tắt đã lọc.

Webhook không trả channel và ts theo cách chat.postMessage trả về. Vì vậy, không tạo SlackMessageReference giả cho adapter webhook.

## 7. Phân biệt lỗi có thể retry và lỗi cần sửa nguyên nhân

Không nên retry mọi lỗi theo cùng một chính sách:

| Tình huống | Outcome | Retry disposition | Lý do |
|---|---|---|---|
| Slack trả ok=true và có channel/ts | ACCEPTED | NEVER | Provider đã xác nhận chấp nhận |
| HTTP 429 có Retry-After | REJECTED | AFTER_DELAY | Chờ đúng thời gian Slack yêu cầu |
| missing_scope | REJECTED | NEVER | Cần cấp quyền phù hợp trước |
| not_in_channel | REJECTED | NEVER | Cần sửa membership/route |
| invalid_payload | REJECTED | NEVER | Cần sửa dữ liệu hoặc formatter |
| Kết nối thất bại trước khi request được gửi | NOT_SENT | AFTER_DELAY | Có thể thử lại vì provider chưa nhận request |
| Timeout sau khi request có thể đã tới Slack | UNKNOWN | RECONCILE_FIRST | Retry ngay có thể tạo message trùng |
| Provider 5xx khi chưa xác định thao tác đã hoàn tất chưa | UNKNOWN | RECONCILE_FIRST | Cần đánh giá semantics của method |
| Mã lỗi mới chưa có mapping | REJECTED hoặc UNKNOWN tùy response | Mặc định không retry tự động | Tránh đoán sai nguyên nhân |

HTTP 429 cần được xử lý theo header Retry-After khi có. Tính thời điểm retry từ số giây provider trả về, lưu vào queue hoặc database và không gửi sớm hơn thời điểm đó. Có thể thêm jitter dương để phân tán worker, nhưng không được làm thời điểm retry sớm hơn Retry-After.

Đối với lỗi 5xx, cần xét loại thao tác. Một lời gọi đọc có thể retry an toàn hơn một lệnh chat.postMessage tạo message mới. Nếu không biết Slack đã thực hiện thao tác hay chưa, dùng UNKNOWN và đối soát trước.

## 8. Không đánh đồng timeout với thất bại chắc chắn

Một timeout có thể xảy ra ở nhiều giai đoạn:

- Trước khi mở kết nối tới Slack.
- Trong lúc gửi request body.
- Sau khi Slack đã nhận và xử lý request nhưng trước khi response về tới ứng dụng.
- Trong lúc ứng dụng đọc response.

Chỉ trường hợp ứng dụng có bằng chứng request chưa được truyền tới provider mới có thể đánh dấu NOT_SENT. Nếu request có thể đã được gửi, hãy đánh dấu UNKNOWN.

Ví dụ: worker gọi chat.postMessage, Slack tạo message thành công, nhưng kết nối bị reset trước khi worker nhận response. Nếu worker lập tức retry, Slack có thể tạo message thứ hai. Không có channel và ts từ response đầu tiên nên backend cũng không có định danh trực tiếp để cập nhật message đó.

Với trạng thái UNKNOWN, có thể:

1. Lưu nguyên nhân transport và thời điểm bắt đầu/kết thúc request.
2. Giữ event ID nội bộ và destination đã dùng.
3. Nếu có cơ chế correlation trong nội dung message, dùng nó để hỗ trợ đối soát; không đưa dữ liệu nhạy cảm vào message.
4. Nếu được phép và cần thiết, đọc dữ liệu hội thoại bằng Web API theo chính sách rate limit để tìm message tương ứng.
5. Chuyển sang trạng thái cần can thiệp nếu không thể xác định chắc chắn.
6. Chỉ retry khi chính sách nghiệp vụ chấp nhận nguy cơ trùng hoặc có cơ chế dedup phù hợp.

Không tuyên bố Slack cung cấp idempotency key cho chat.postMessage nếu API đang dùng không hỗ trợ. Outbox giúp giữ công việc bền vững nhưng tự nó không tạo exactly-once delivery giữa database và Slack.

## 9. Giữ nguyên provider code qua nhiều tầng

Mã lỗi gốc có thể đi qua nhiều tầng: Slack adapter, notification service, queue worker, database và dashboard vận hành. Nếu mỗi tầng tự chuyển mã thành một chuỗi khác, thông tin ban đầu sẽ bị mất.

Một nguyên tắc tốt:

- providerErrorCode: giữ nguyên mã lỗi đã nhận từ provider.
- failureCategory: nhóm lỗi nội bộ đã chuẩn hóa.
- safeSummary: câu mô tả ngắn dành cho người vận hành.
- retryDisposition: quyết định của policy hiện tại.
- providerRequestId: ID đối soát do provider cung cấp nếu có.
- eventId và attemptNo: liên kết với sự kiện và lần thử nội bộ.

Ví dụ một record:

~~~json
{
  "eventId": "evt_01JQ8N4M",
  "attemptNo": 2,
  "provider": "slack",
  "operation": "chat.postMessage",
  "outcome": "REJECTED",
  "failureCategory": "AUTHORIZATION",
  "retryDisposition": "NEVER",
  "providerErrorCode": "missing_scope",
  "httpStatus": 200,
  "providerRequestId": null,
  "safeSummary": "Slack app lacks a required permission",
  "observedAt": "2026-12-13T10:20:00Z"
}
~~~

Đây là schema minh họa, không phải response JSON nguyên bản của Slack. Điểm quan trọng là providerErrorCode vẫn giữ missing_scope dù ứng dụng dùng category AUTHORIZATION và summary bằng ngôn ngữ khác.

Không đổi mã lỗi thành bản dịch tiếng Việt trong trường providerErrorCode. Nếu cần hiển thị bản dịch, dùng trường summary riêng.

## 10. Lưu từng attempt và trạng thái tổng thể

Không chỉ ghi đè last_error trên một bản ghi notification. Nếu lần đầu gặp rate limit, lần sau gặp lỗi token, lịch sử bị ghi đè sẽ khiến đội vận hành không hiểu vì sao trạng thái thay đổi.

Có thể tách bảng trạng thái tổng thể và bảng attempt:

~~~sql
CREATE TABLE notification_delivery (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id VARCHAR(100) NOT NULL,
    workspace_key VARCHAR(100) NOT NULL,
    destination_key VARCHAR(100) NOT NULL,
    delivery_status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    accepted_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (event_id, workspace_key, destination_key)
);

CREATE TABLE notification_delivery_attempt (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    delivery_id BIGINT NOT NULL,
    attempt_no INTEGER NOT NULL,
    provider VARCHAR(40) NOT NULL,
    operation VARCHAR(80) NOT NULL,
    outcome VARCHAR(24) NOT NULL,
    failure_category VARCHAR(40),
    retry_disposition VARCHAR(32),
    provider_error_code VARCHAR(160),
    http_status INTEGER,
    retry_after_header VARCHAR(40),
    provider_request_id VARCHAR(160),
    safe_diagnostic_json TEXT,
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    UNIQUE (delivery_id, attempt_no)
);
~~~

Kiểu identity và JSON column cần điều chỉnh theo database được dùng. Có thể lưu safe_diagnostic_json bằng JSON/JSONB nếu hệ quản trị hỗ trợ.

Bảng delivery giữ trạng thái hiện tại để worker truy vấn nhanh. Bảng attempt lưu lịch sử từng lần gọi, bao gồm mã lỗi gốc và chẩn đoán. Nếu lần gửi thứ ba thành công, hai lần trước vẫn còn để phân tích retry và cải thiện cấu hình.

Khi Slack xác nhận thành công, cập nhật accepted_at, trạng thái SENT và lưu channel/ts ở bảng message reference phù hợp. Nếu database lỗi sau khi Slack đã xác nhận, đừng đổi kết quả provider thành REJECTED; cần ghi nhận tình huống persistence/reconciliation riêng để đối soát.

## 11. Xây dựng mapper tập trung nhưng không biến mã provider thành enum

Một mapper có thể phân loại mã lỗi Slack:

~~~java
public class SlackErrorMapper {
    public DeliveryResult fromApiError(
            String eventId,
            String operation,
            String providerCode,
            Integer httpStatus,
            String retryAfter,
            Instant observedAt) {

        String code = providerCode == null ? "" : providerCode;

        DeliveryFailureCategory category;
        RetryDisposition retry;

        switch (code) {
            case "ratelimited" -> {
                category = DeliveryFailureCategory.RATE_LIMITED;
                retry = RetryDisposition.AFTER_DELAY;
            }
            case "invalid_auth", "token_revoked" -> {
                category = DeliveryFailureCategory.AUTHENTICATION;
                retry = RetryDisposition.NEVER;
            }
            case "missing_scope" -> {
                category = DeliveryFailureCategory.AUTHORIZATION;
                retry = RetryDisposition.NEVER;
            }
            case "channel_not_found", "not_in_channel" -> {
                category = DeliveryFailureCategory.DESTINATION;
                retry = RetryDisposition.NEVER;
            }
            case "invalid_payload", "invalid_blocks", "msg_too_long" -> {
                category = DeliveryFailureCategory.INVALID_REQUEST;
                retry = RetryDisposition.NEVER;
            }
            default -> {
                category = DeliveryFailureCategory.UNKNOWN;
                retry = RetryDisposition.NEVER;
            }
        }

        ProviderDiagnostic diagnostic = new ProviderDiagnostic(
                "slack",
                operation,
                providerCode,
                httpStatus,
                retryAfter,
                null,
                observedAt,
                Map.of());

        return new DeliveryResult(
                eventId,
                DeliveryOutcome.REJECTED,
                category,
                retry,
                diagnostic,
                null,
                observedAt,
                "Slack rejected the operation");
    }
}
~~~

Danh sách case ở đây là mapping minh họa cho các lỗi thường gặp. Cần đối chiếu method và phiên bản Slack API đang sử dụng, rồi bổ sung mã mới khi quan sát thực tế. providerCode được đưa nguyên văn vào ProviderDiagnostic, không bị thay bằng enum.

Trong production, HTTP 429 cần được ưu tiên xử lý theo status/header ngay cả khi body không có mã lỗi mà mapper nhận diện. Với Web API response ok=false ở HTTP 200, dùng error code trong JSON. Với Incoming Webhook, parser phải xử lý body văn bản theo hợp đồng webhook thay vì cố parse JSON Web API.

Không dùng Map.of() nếu cần đưa giá trị null; ví dụ trên chỉ có map rỗng. Khi thêm thuộc tính, lọc giá trị null và loại bỏ dữ liệu nhạy cảm trước khi tạo record.

## 12. Phân loại lỗi transport và lỗi provider

Lỗi provider là response Slack đã gửi về. Lỗi transport là vấn đề trên đường truyền hoặc client. Hai loại này cần được giữ riêng:

| Lớp lỗi | Ví dụ | Thông tin nên lưu |
|---|---|---|
| Provider response | missing_scope, channel_not_found | Provider code, HTTP status, API method |
| Rate limit | HTTP 429, Retry-After | Status, header nguyên văn, retry time đã tính |
| DNS/connect | Không phân giải hostname hoặc không mở được kết nối | Exception type, giai đoạn lỗi, thời lượng |
| TLS | Chứng thư không hợp lệ hoặc handshake thất bại | Exception type và hostname đã cấu hình, không log URL secret |
| Read timeout | Đã gửi request nhưng không nhận response kịp | Outcome UNKNOWN nếu provider có thể đã xử lý |
| Serialization | Không tạo được JSON trước khi gửi | NOT_SENT, loại lỗi formatter |
| Local validation | Thiếu channel ID hoặc message rỗng | NOT_SENT, field lỗi đã lọc |

Không gắn một provider code giả như timeout vào trường providerErrorCode nếu Slack không trả mã đó. Hãy dùng failureCategory=TRANSPORT, providerErrorCode=null và lưu exception class/message đã làm sạch trong chẩn đoán nội bộ.

Điều này giúp dashboard phân biệt “Slack từ chối request” với “ứng dụng không biết request có tới Slack hay không”.

## 13. Chẩn đoán an toàn và tránh lộ secret

Thông tin chẩn đoán cần hữu ích nhưng không được chứa credential hoặc nội dung nhạy cảm. Không log trực tiếp toàn bộ request/response của Slack SDK hoặc WebClient ở production nếu chúng có thể chứa token, URL webhook, payload và dữ liệu người dùng.

Nên lưu hoặc log:

- Event ID nội bộ và attempt number.
- Provider, transport và API method.
- Workspace key và destination key nội bộ.
- HTTP status và provider error code nguyên văn.
- Retry-After và thời điểm retry đã tính.
- Provider request ID nếu response có cung cấp.
- Exception class và thông điệp đã được lọc, cắt độ dài.
- Thời gian gửi, thời gian nhận response và duration.
- channel/ts khi được phép theo chính sách lưu trữ.

Không lưu hoặc log:

- Bot token, refresh token, client secret hoặc Signing Secret.
- Incoming Webhook URL và upload URL tạm thời.
- Header Authorization, cookie hoặc session data.
- Toàn bộ message body nếu có dữ liệu khách hàng hoặc bí mật nội bộ.
- Raw response body không giới hạn hoặc có thể chứa thông tin nhạy cảm.
- Signed URL chứa credential trong query string.

Khi lưu provider code, hãy giới hạn độ dài, loại bỏ ký tự điều khiển và tránh cho phép chuỗi lỗi chèn dòng log mới. Giữ nguyên code sau bước kiểm tra hợp lệ, không tự động lowercase hoặc dịch nếu muốn tra cứu chính xác.

Nếu cần lưu raw response để điều tra sự cố nghiêm trọng, hãy dùng kho hạn chế quyền truy cập, mã hóa, retention ngắn và quy trình phê duyệt riêng. Mặc định chỉ lưu các trường chẩn đoán có cấu trúc đã được allow-list.

## 14. Dùng kết quả chuẩn hóa trong Spring worker

Worker không nên hiểu chi tiết mọi response của Slack. Adapter trả DeliveryResult; worker dựa trên outcome và retry disposition để cập nhật outbox.

~~~java
public void process(NotificationJob job) {
    DeliveryResult result = sender.send(job.command());

    attemptRepository.save(
            DeliveryAttempt.from(job, result));

    switch (result.outcome()) {
        case ACCEPTED -> {
            deliveryRepository.markSent(
                    job.deliveryId(),
                    result.messageReference(),
                    result.completedAt());
        }
        case NOT_SENT, REJECTED -> {
            if (result.retryDisposition() == RetryDisposition.AFTER_DELAY) {
                scheduleRetry(job, result);
            } else {
                deliveryRepository.markFailed(job.deliveryId(), result);
            }
        }
        case UNKNOWN -> {
            deliveryRepository.markForReconciliation(
                    job.deliveryId(),
                    result);
        }
    }
}
~~~

Đây là luồng điều phối minh họa. Nếu NOT_SENT là lỗi mạng tạm thời, policy có thể lên lịch retry; nếu là validation error, không retry. Trong triển khai thật, worker cần xem thêm failureCategory, số lần thử, deadline và retryAt cụ thể trước khi quyết định.

Với REJECTED do HTTP 429, adapter hoặc mapper có thể trả AFTER_DELAY cùng thời điểm retry đã tính từ Retry-After. Với lỗi cấu hình như missing_scope, trả NEVER và lưu mã gốc để đội vận hành sửa quyền. Với UNKNOWN, không chuyển thẳng sang FAILED hoặc RETRY; cần đối soát theo policy.

Chỉ một tầng nên sở hữu retry. Nếu Slack SDK, WebClient và worker cùng tự retry, số request có thể nhân lên và làm mất khả năng kiểm soát attempt count. Hãy cấu hình SDK theo cách phù hợp với retry owner của ứng dụng.

## 15. Kiểm thử mapping và bảo toàn chẩn đoán

Mapper là logic quan trọng nên có unit test riêng. Mục tiêu không chỉ là category đúng mà còn là provider code nguyên văn không bị mất.

Các ca kiểm thử:

1. ok=true với channel và ts tạo outcome ACCEPTED và giữ đúng message reference.
2. ok=false với missing_scope tạo category AUTHORIZATION, retry NEVER và provider code vẫn là missing_scope.
3. channel_not_found và not_in_channel giữ hai mã gốc riêng biệt dù cùng category destination.
4. HTTP 429 lưu status và Retry-After, không retry trước thời điểm provider cho phép.
5. Incoming Webhook body ok tạo outcome ACCEPTED.
6. Incoming Webhook trả body lỗi được lưu nguyên mã hợp lệ sau khi lọc, không parse như Web API JSON.
7. Mã provider mới chưa biết vẫn được lưu nguyên văn và không tự động retry.
8. Lỗi DNS/connect được phân biệt với read timeout sau khi request có thể đã gửi.
9. Timeout sau chat.postMessage tạo UNKNOWN và đi vào reconciliation.
10. Response thành công nhưng thiếu channel hoặc ts không tạo message reference giả.
11. Lỗi database sau provider acceptance không biến thành provider rejection.
12. Log/diagnostic không chứa bot token, webhook URL, Authorization header hoặc payload nhạy cảm.
13. Lịch sử attempt giữ mã lỗi cũ sau khi lần retry tiếp theo thành công.
14. Worker chỉ thực hiện retry một lần theo policy, không retry lồng giữa nhiều tầng.

Ví dụ test bảo toàn mã lỗi:

~~~java
@Test
void preservesOriginalSlackErrorCode() {
    SlackErrorMapper mapper = new SlackErrorMapper();

    DeliveryResult result = mapper.fromApiError(
            "evt-123",
            "chat.postMessage",
            "missing_scope",
            200,
            null,
            Instant.parse("2026-12-13T10:20:00Z"));

    assertEquals(DeliveryOutcome.REJECTED, result.outcome());
    assertEquals(
            DeliveryFailureCategory.AUTHORIZATION,
            result.failureCategory());
    assertEquals(
            "missing_scope",
            result.diagnostic().providerErrorCode());
    assertEquals(
            RetryDisposition.NEVER,
            result.retryDisposition());
}
~~~

Bổ sung test cho mã lỗi chưa biết để bảo đảm mapper không xóa chuỗi gốc hoặc biến mọi lỗi thành retryable. Dùng fake Slack client hoặc mock HTTP server để kiểm thử response; không cần gửi lỗi giả vào workspace production.

## 16. Checklist trước khi đưa vào production

- [ ] Kết quả provider được chuẩn hóa thành outcome rõ ràng.
- [ ] Outcome tách biệt với trạng thái notification nội bộ.
- [ ] Nhóm lỗi nội bộ không thay thế provider error code gốc.
- [ ] Mã lỗi được lưu dưới dạng chuỗi và giữ nguyên chính tả.
- [ ] Slack Web API kiểm tra ok, không chỉ HTTP status.
- [ ] Incoming Webhook kiểm tra cả HTTP status và body ok.
- [ ] HTTP 429 lưu Retry-After và lên lịch retry đúng thời điểm.
- [ ] Lỗi auth, scope, destination và payload không bị retry vô hạn.
- [ ] Timeout sau khi gửi có thể tạo UNKNOWN và được đối soát.
- [ ] Thành công lưu channel/ts từ Slack khi response cung cấp.
- [ ] Mỗi lần thử có attempt record riêng để giữ lịch sử lỗi.
- [ ] Provider request ID và diagnostic fields chỉ lưu khi có và đã lọc.
- [ ] Không log token, webhook URL, Authorization header hoặc raw payload nhạy cảm.
- [ ] Có unit test cho mapping, retry disposition và bảo toàn provider code.
- [ ] Có integration test cho Web API, Incoming Webhook, 429 và timeout.
- [ ] Dashboard phân biệt lỗi provider, lỗi transport và kết quả chưa xác định.

Chuẩn hóa kết quả giúp các worker và adapter xử lý Slack nhất quán, còn việc giữ mã lỗi gốc giúp đội vận hành tra cứu nguyên nhân thực tế. Khi tách outcome, failure category, retry disposition và provider diagnostics, ứng dụng Java/Spring có thể quyết định retry có kiểm soát, giữ lịch sử từng attempt và tránh coi một timeout là thất bại chắc chắn hoặc coi HTTP 200 là thành công của Slack API.

## Tài liệu tham khảo

- [Slack Web API error handling](https://docs.slack.dev/apis/web-api/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack Java SDK Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
