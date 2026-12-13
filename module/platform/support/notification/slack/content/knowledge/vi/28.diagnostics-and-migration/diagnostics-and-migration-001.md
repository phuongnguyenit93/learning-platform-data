# Webhook phản hồi thành công nhưng tin không nằm ở channel mong đợi

Incoming Webhook của Slack có thể trả HTTP 200 và body `ok` trong khi người vận hành không tìm thấy tin nhắn ở channel đang kiểm tra. Trường hợp này thường xuất phát từ việc ứng dụng đang dùng webhook URL gắn với một conversation hoặc workspace khác, cấu hình destination bị lệch giữa các môi trường, hoặc message được gửi vào thread nên không xuất hiện như một message gốc trong channel timeline.

Với SUPPORT_NOTIFICATION_SLACK trên Java/Spring, không suy ra channel thực tế từ tên channel trong YAML hay từ trường `channel` tự thêm vào payload. Incoming Webhook URL được Slack cấu hình cho một conversation cụ thể; webhook hiện đại không cho đổi channel đích bằng cách truyền `channel` trong JSON payload. Khi OAuth cấp webhook, Slack trả metadata như channel ID và channel name cùng URL. Ứng dụng cần lưu metadata đó cạnh secret reference và xác minh mapping trước khi gửi.

## 1. Hiểu chính xác ý nghĩa của phản hồi thành công

Incoming Webhook có response contract khác với Slack Web API:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

ok
~~~

Response `200` với body `ok` xác nhận Slack đã chấp nhận request webhook. Nó không trả `channel`, `ts` hay message object để ứng dụng xác minh channel đích sau khi gửi. Do đó, kết quả thành công chỉ chứng minh request tới webhook endpoint đã được chấp nhận; nó không chứng minh URL đó thuộc channel mà ứng dụng dự định.

Không áp dụng cách parse Web API response `{"ok": true}` cho Incoming Webhook. Ngược lại, cũng không đánh dấu thành công chỉ vì một HTTP client nhận status 200 từ bất kỳ host nào. Adapter cần xác minh endpoint là Slack webhook host được cấu hình, status phù hợp và response body là giá trị thành công mà Slack quy định.

| Quan sát | Kết luận có thể rút ra | Điều chưa thể kết luận |
|---|---|---|
| HTTP 200, body `ok` từ Slack webhook endpoint | Slack chấp nhận request webhook | Channel có đúng destination nghiệp vụ hay không |
| HTTP 200 từ proxy hoặc host không mong đợi | Một HTTP server đã trả lời | Slack đã nhận message hay chưa |
| HTTP 200, body khác `ok` | Response không khớp contract thành công | Không tự động coi là accepted |
| HTTP 4xx/5xx | Request bị từ chối hoặc endpoint gặp lỗi | Cần đọc response cụ thể trước khi retry |
| Timeout sau khi gửi | Kết quả có thể chưa xác định | Không thể khẳng định Slack chưa tạo message |

## 2. Webhook URL gắn với conversation đã cấu hình

Incoming Webhook URL là credential đại diện cho một cấu hình webhook của Slack app. Khi webhook được cấp cho workspace và channel, Slack gắn URL đó với conversation đích. Payload gửi qua URL sẽ được đăng vào conversation đã cấu hình.

Ví dụ payload:

~~~json
{
  "text": "Cảnh báo: dịch vụ payment đang có lỗi."
}
~~~

Không thể dùng payload sau để yêu cầu webhook hiện đại chuyển message sang một channel khác:

~~~json
{
  "channel": "C999OTHER",
  "text": "Cảnh báo cần gửi vào channel khác."
}
~~~

Trường `channel` không phải cơ chế định tuyến channel cho Incoming Webhooks hiện đại. Nếu cần gửi đến nhiều channel, cấu hình và lưu webhook URL riêng cho từng destination được Slack cấp, hoặc dùng Web API `chat.postMessage` với bot token có quyền phù hợp để chỉ định channel trong request.

Không cố sửa URL bằng cách thay một đoạn path, ghép channel ID vào URL hoặc lấy URL từ tên channel. Webhook URL phải được dùng nguyên vẹn từ credential store.

## 3. Các nguyên nhân thường gặp

| Nguyên nhân | Dấu hiệu | Cách xác minh |
|---|---|---|
| Secret reference trỏ nhầm webhook URL | Request thành công nhưng message nằm ở channel khác | Kiểm tra installation, credential version và metadata destination của secret |
| Dùng nhầm workspace | Channel cùng tên tồn tại ở nhiều workspace | Đối chiếu `team_id` và workspace trong Slack UI |
| Profile staging dùng secret production hoặc ngược lại | Lỗi chỉ xảy ra ở một môi trường/deployment | Kiểm tra active Spring profile và secret reference đã resolve |
| Destination mapping cũ | Channel đã đổi nhưng webhook URL chưa được cập nhật | So sánh channel ID trong cấu hình với metadata lúc OAuth cấp webhook |
| Tin nhắn nằm trong thread | Channel đúng nhưng không thấy message ở timeline gốc | Kiểm tra payload có `thread_ts` và mở thread của message cha |
| Tên channel đã thay đổi | Tìm theo tên cũ không thấy | Dùng channel ID ổn định và tên hiện tại |
| Message bị xóa hoặc bị automation dọn | Webhook từng trả `ok`, sau đó message biến mất | Kiểm tra audit/log của workflow hoặc app quản trị có quyền xóa |
| HTTP 200 đến từ proxy/mock endpoint | Body hoặc host khác response Slack mong đợi | Kiểm tra host đích, TLS, response body và cấu hình proxy |

Trong thực tế, hãy kiểm tra destination mapping và webhook secret trước. Đây là hai nơi dễ lệch nhất khi cùng một ứng dụng có nhiều môi trường hoặc nhiều tenant.

## 4. Lưu metadata đích gửi cùng webhook secret

Khi hoàn tất OAuth và Slack trả thông tin Incoming Webhook, lưu metadata destination cùng secret reference. Response OAuth có thể cung cấp:

- `incoming_webhook.url`: URL credential dùng gửi message.
- `incoming_webhook.channel_id`: ID conversation được gắn với webhook.
- `incoming_webhook.channel`: tên channel tại thời điểm cấp.
- `incoming_webhook.configuration_url`: đường dẫn quản trị cấu hình webhook.
- `team.id` hoặc enterprise context: workspace/tổ chức chứa installation.

Chỉ lưu URL trong secret manager hoặc kho credential được mã hóa. Bảng cấu hình nghiệp vụ nên giữ metadata và tham chiếu tới secret:

~~~sql
CREATE TABLE slack_webhook_destination (
    tenant_id          UUID NOT NULL,
    installation_id    UUID NOT NULL,
    team_id             VARCHAR(40) NOT NULL,
    channel_id          VARCHAR(40) NOT NULL,
    channel_name        VARCHAR(200),
    secret_reference    VARCHAR(300) NOT NULL,
    credential_version  INTEGER NOT NULL,
    environment_name    VARCHAR(40) NOT NULL,
    status              VARCHAR(30) NOT NULL,
    updated_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (tenant_id, installation_id, channel_id, environment_name)
);
~~~

Đây là schema minh họa; điều chỉnh khóa chính theo mô hình tenant và khả năng một installation có nhiều webhook. Không lưu webhook URL plaintext trong bảng cấu hình, log hoặc message queue. `channel_id` và `team_id` là metadata để đối chiếu; secret reference mới là đường dẫn tới credential thực.

Khi Slack trả metadata lúc OAuth, đừng chỉ lưu URL rồi bỏ `channel_id`. Nếu thiếu metadata từ installation cũ, cần yêu cầu quản trị viên xác nhận lại destination hoặc thực hiện quy trình cấp webhook mới để tạo mapping đáng tin cậy. Không đoán channel từ tên secret.

## 5. Quy trình chẩn đoán theo thứ tự

Khi webhook trả thành công nhưng tin không nằm ở channel dự kiến, thực hiện lần lượt:

1. **Xác định deployment:** ghi nhận service instance, environment, Spring profile và tenant context.
2. **Xác định destination logic:** lấy destination key mà notification router đã chọn, channel ID mong đợi và workspace ID.
3. **Xác định credential reference:** ghi secret reference và credential version đã resolve; không in URL.
4. **Đối chiếu webhook metadata:** so sánh `team_id` và `channel_id` lưu lúc cấp webhook với destination mong đợi.
5. **Kiểm tra request:** xác nhận payload không cố định tuyến bằng trường `channel`; kiểm tra có `thread_ts` hay không.
6. **Kiểm tra HTTP response:** xác nhận request đi tới Slack webhook host, status và body khớp contract.
7. **Tìm message trong Slack:** chọn đúng workspace, dùng channel ID và tìm một marker duy nhất trong nội dung cùng khoảng thời gian gửi.
8. **Kiểm tra thread và automation:** mở thread liên quan, xem message có bị xóa hoặc di chuyển khỏi luồng hiển thị bởi automation hay không.
9. **Sửa mapping:** cập nhật secret reference/metadata sau khi đã xác nhận webhook đúng; không đổi payload để thử channel ngẫu nhiên.
10. **Gửi smoke test có kiểm soát:** gửi một message nhận diện vào channel test đã xác nhận và ghi lại kết quả.

Không thực hiện retry chỉ để “thử xem có vào đúng channel không” khi lần gửi trước đã trả `ok`. Request có thể đã tạo message ở channel khác; gửi lại có thể tạo duplicate.

## 6. Xác minh đúng workspace và channel trong Slack

Tên channel không phải định danh đủ mạnh. Hai workspace có thể đều có `#alerts`, và tên channel có thể đổi trong khi ID giữ nguyên. Khi điều tra:

- Mở đúng workspace theo `team_id` đã lưu khi installation được cấp.
- Tìm channel bằng ID hoặc đối chiếu ID trong thông tin channel, không chỉ dựa vào tên hiển thị.
- Xem channel hiện tại có tên khác với `channel_name` cũ hay không.
- Xác nhận người điều tra có quyền truy cập channel; private channel có thể không hiển thị với người không phải thành viên.
- Kiểm tra message trong thread nếu payload có `thread_ts`.
- Tìm bằng một marker duy nhất và khoảng thời gian gần thời điểm gửi; không chỉ tìm một câu chung có thể xuất hiện ở nhiều channel.

Nếu workspace hoặc channel không đúng, message vẫn có thể được gửi thành công bởi webhook URL đó. Đây là lỗi destination configuration; status 200 không phát hiện được vì webhook đã thực hiện đúng cấu hình gắn với URL.

## 7. Kiểm tra thread_ts và vị trí hiển thị

Incoming Webhook có thể gửi message vào thread khi payload có `thread_ts` trỏ tới timestamp của message gốc. Trong trường hợp đó, message là reply của thread và có thể không xuất hiện như một message gốc độc lập trên channel timeline.

Ví dụ payload có thread:

~~~json
{
  "text": "Cập nhật: tiến trình xử lý vẫn đang chạy.",
  "thread_ts": "1734000000.000100"
}
~~~

Khi nghi ngờ message nằm trong thread:

1. Lấy `thread_ts` từ payload đã redacted hoặc delivery metadata.
2. Xác định channel gắn với webhook URL.
3. Mở message gốc có timestamp tương ứng.
4. Mở thread và kiểm tra reply gần thời điểm gửi.

Không dùng `thread_ts` để thay đổi channel. Thread thuộc conversation của message gốc; nó chỉ quyết định vị trí reply trong conversation đã gắn với webhook.

Nếu nghiệp vụ yêu cầu message gốc ở channel, bỏ `thread_ts` khỏi payload và dùng destination webhook đã xác minh. Nếu nghiệp vụ yêu cầu reply, lưu cả channel ID và parent timestamp trong delivery record để có thể điều tra.

## 8. Kiểm tra profile và secret reference trong Spring

Một ứng dụng có thể có destination khác nhau theo profile:

~~~yaml
# application-staging.yml
notifications:
  slack:
    environment: staging
    destinations:
      operations:
        team-id: T_STAGING
        channel-id: C_STAGING
        webhook-secret-ref: secret/slack/staging/operations
~~~

~~~yaml
# application-prod.yml
notifications:
  slack:
    environment: production
    destinations:
      operations:
        team-id: T_PRODUCTION
        channel-id: C_PRODUCTION
        webhook-secret-ref: secret/slack/production/operations
~~~

Các ID và secret reference ở ví dụ chỉ là placeholder. Không đặt webhook URL thật trong YAML. Khi khởi tạo sender, resolve secret từ reference tương ứng và xác minh metadata destination:

~~~java
public record SlackWebhookDestination(
    String environment,
    String teamId,
    String channelId,
    String secretReference,
    int credentialVersion
) {}

public class SlackWebhookResolver {
    private final DestinationRepository destinations;
    private final SecretProvider secrets;

    public ResolvedWebhook resolve(
        TenantId tenantId,
        String destinationKey,
        String activeEnvironment
    ) {
        SlackWebhookDestination destination = destinations
            .findActive(tenantId, destinationKey, activeEnvironment)
            .orElseThrow(() -> new IllegalStateException(
                "Slack destination is not configured for this environment"
            ));

        String webhookUrl = secrets.read(destination.secretReference());
        return new ResolvedWebhook(destination, webhookUrl);
    }
}
~~~

`ResolvedWebhook` chỉ nên tồn tại trong phạm vi cần gửi và không có `toString()` in URL. Không cache secret plaintext lâu hơn cần thiết. Nếu cache destination, key phải gồm tenant, environment, destination key và credential version.

## 9. Ghi log đủ để tìm lỗi nhưng không lộ webhook URL

Log theo từng lần gửi nên lưu các trường:

- `tenant_id` và `installation_id`.
- `environment` và Spring profile.
- Destination key, `team_id`, `channel_id` mong đợi.
- Secret reference đã resolve và credential version, nếu policy cho phép log reference.
- Có hay không `thread_ts`; có thể lưu parent timestamp nếu cần điều tra.
- HTTP status, response body đã chuẩn hóa và outcome.
- Notification ID, correlation ID và thời điểm gửi.

Không log:

- Toàn bộ Incoming Webhook URL.
- URL path chứa credential hoặc một phần URL có thể tái tạo credential.
- Authorization header, bot token, signing secret hoặc app-level token.
- Payload đầy đủ nếu có dữ liệu khách hàng nhạy cảm.

Nếu cần so sánh xem hai workload có đang dùng cùng credential hay không, có thể tính fingerprint một chiều bằng HMAC với khóa chẩn đoán riêng và chỉ log fingerprint đã rút gọn. Không dùng hash không khóa của URL như một cách thay thế secret storage; fingerprint chỉ phục vụ đối chiếu, không được dùng để xác thực.

Ví dụ log an toàn:

~~~json
{
  "event": "slack_webhook_delivery",
  "tenant_id": "tenant-42",
  "installation_id": "install-17",
  "environment": "staging",
  "destination_key": "operations",
  "expected_team_id": "T_STAGING",
  "expected_channel_id": "C_STAGING",
  "credential_version": 4,
  "has_thread_ts": false,
  "http_status": 200,
  "response": "ok",
  "outcome": "accepted"
}
~~~

Các giá trị trong log là dữ liệu giả lập. Không ghi secret reference nếu tên path nội bộ cũng bị coi là nhạy cảm trong môi trường của bạn.

## 10. Xác minh response trong Java/Spring

Với Incoming Webhook, adapter cần kiểm tra HTTP status và response body theo contract webhook, không parse như JSON Web API:

~~~java
public WebhookResult classify(
    int httpStatus,
    String responseBody
) {
    String body = responseBody == null ? "" : responseBody.trim();

    if (httpStatus == 200 && "ok".equals(body)) {
        return WebhookResult.accepted();
    }

    if (httpStatus == 429) {
        return WebhookResult.rateLimited();
    }

    if (httpStatus >= 500) {
        return WebhookResult.retryable("slack_webhook_server_error");
    }

    return WebhookResult.rejected(
        "unexpected_webhook_response",
        httpStatus
    );
}
~~~

Đây là classifier tối giản. Trong triển khai thật, cần đọc `Retry-After` khi status 429, giữ response body đã giới hạn kích thước để chẩn đoán và phân biệt timeout/transport failure. Không log raw response nếu có khả năng chứa dữ liệu không mong muốn.

Khi classifier trả accepted, lưu destination logic và credential version đã dùng:

~~~java
deliveryRepository.markAccepted(
    notificationId,
    destination.teamId(),
    destination.channelId(),
    destination.credentialVersion(),
    acceptedAt
);
~~~

Các tham số trên phản ánh destination mà ứng dụng đã resolve, không phải channel được Slack xác nhận trong response. Vì Incoming Webhook response không trả channel ID hoặc timestamp message, hãy đặt tên trạng thái là `ACCEPTED_BY_SLACK_WEBHOOK` và giữ nguồn gốc destination để audit.

## 11. Khi nào nên chuyển sang Web API?

Incoming Webhook phù hợp khi mỗi destination có URL gắn cố định và ứng dụng chỉ cần đăng message vào conversation đó. Nếu nghiệp vụ cần chọn channel động theo tenant, service, severity hoặc routing rule, Web API thường phù hợp hơn:

| Nhu cầu | Incoming Webhook | Web API chat.postMessage |
|---|---|---|
| Gửi vào destination cố định | Phù hợp | Phù hợp |
| Chọn channel theo từng request | Cần chọn URL đã gắn với channel | Truyền channel ID trong request |
| Xác minh channel từ response | Response không trả channel/message reference | Response thành công có thể trả channel và ts |
| Cần bot token và OAuth scopes | Dùng webhook credential | Cần bot token và scope phù hợp |
| Gửi reply vào thread | Có thể dùng thread_ts | Có thể dùng thread_ts |
| Theo dõi/cập nhật message sau gửi | Hạn chế hơn | Có thể dùng message reference và API method phù hợp |

Với Web API, sau khi `response.isOk()` là true, so sánh `response.getChannel()` với channel ID dự kiến và lưu `response.getTs()`. Nếu Slack chấp nhận request vào channel khác với mapping nội bộ, tạo cảnh báo cấu hình và dừng các lần gửi tiếp theo tới destination đó. Vẫn cần nhớ `ok=true` không chứng minh người dùng đã đọc message.

Không chuyển sang Web API chỉ để che lỗi mapping. Trước tiên xác định yêu cầu thực sự là destination cố định hay định tuyến động, sau đó chọn transport và quyền phù hợp.

## 12. Kiểm thử lỗi destination bằng workspace thử nghiệm

Tạo test với hai workspace hoặc hai channel thử nghiệm có tên dễ nhầm để chứng minh ứng dụng không dựa vào tên hiển thị:

1. Cấp webhook cho channel A và lưu metadata `team_id`/`channel_id` của A.
2. Cấu hình destination logic mong đợi là channel B.
3. Giả lập resolver trả webhook của A; xác nhận pre-send validation phát hiện metadata không khớp B và không gửi.
4. Gửi webhook đúng vào channel A trong test tích hợp; xác nhận Slack trả response thành công.
5. Gửi một message có `thread_ts`; xác nhận message xuất hiện trong thread, không phải root timeline.
6. Đổi tên channel nhưng giữ channel ID; xác nhận mapping theo ID vẫn đúng.
7. Thử profile staging trỏ tới secret reference production; xác nhận policy chặn mismatch.
8. Xác nhận log chỉ ghi destination metadata và credential version, không ghi URL.

Mock HTTP server có thể kiểm tra status/body contract, nhưng chỉ Slack workspace thử nghiệm mới xác nhận URL thật được gắn với channel nào. Không gửi thử vào channel production để dò đích.

## 13. Những lỗi cần tránh khi sửa sự cố

| Cách xử lý sai | Vì sao nguy hiểm | Cách xử lý đúng |
|---|---|---|
| Thêm `channel` vào webhook payload để đổi channel | Webhook hiện đại không dùng field này để override destination | Chọn webhook URL đã gắn đúng channel hoặc dùng Web API |
| Chỉ lưu URL, không lưu channel/team metadata | Không thể đối chiếu destination mong đợi | Lưu channel ID, team ID và secret reference cùng nhau |
| Dùng tên channel làm khóa | Tên có thể trùng hoặc đổi | Dùng channel ID và workspace identity |
| Dùng chung webhook secret giữa staging và production | Có thể gửi dữ liệu thử nghiệm vào channel thật | Tách secret reference theo environment |
| Log toàn bộ webhook URL để debug | Làm lộ credential có thể gửi message | Log secret reference/version và fingerprint một chiều nếu cần |
| Retry sau response `ok` vì không tìm thấy message ở nơi dự kiến | Có thể tạo duplicate ở channel mà webhook thực sự gắn vào | Kiểm tra workspace, channel, thread và automation trước |
| Coi HTTP 200 từ mọi host là Slack accepted | Proxy hoặc mock server cũng có thể trả 200 | Kiểm tra host, TLS và body contract |
| Bỏ qua `thread_ts` | Message có thể nằm trong thread | Lưu và kiểm tra parent timestamp |

## 14. Checklist trước khi kết luận webhook gửi sai channel

- Đã xác định đúng environment, Spring profile và tenant context.
- Destination router chọn đúng destination key.
- `team_id` và `channel_id` mong đợi lấy từ cấu hình đã xác minh.
- Secret reference trỏ tới webhook URL của đúng installation.
- Metadata webhook lúc OAuth cấp có channel ID và workspace identity khớp destination.
- Không dựa vào trường `channel` trong webhook payload để định tuyến.
- Đã kiểm tra `thread_ts` và message gốc nếu message không xuất hiện trên timeline.
- Đã tìm trong đúng workspace và channel ID, không chỉ tìm theo tên channel.
- Response host, HTTP status và body đúng contract Incoming Webhook.
- Log không chứa URL credential hoặc token.
- Không retry một request đã được Slack xác nhận `ok` chỉ vì chưa tìm thấy message.
- Nếu cần chọn channel động, đã đánh giá chuyển sang Web API `chat.postMessage`.
- Smoke test dùng workspace/channel thử nghiệm và có marker dễ nhận biết.

Incoming Webhook phản hồi `ok` nhưng message không nằm ở channel mong đợi thường là vấn đề mapping giữa destination logic và webhook URL đã được Slack cấp. Hãy đối chiếu workspace, channel ID, installation, environment và secret reference; kiểm tra thêm `thread_ts` nếu message nằm trong thread. Vì response webhook không trả channel hoặc timestamp message, cần lưu metadata destination ngay khi cấp credential. Nếu ứng dụng phải chọn channel động và xác minh channel từ response, dùng Web API `chat.postMessage` với bot token và scope phù hợp.
