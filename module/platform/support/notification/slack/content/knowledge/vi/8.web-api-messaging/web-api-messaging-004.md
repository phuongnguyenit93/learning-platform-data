# Phân biệt HTTP 200 với `ok=false` trong JSON của Web API

## HTTP status và kết quả nghiệp vụ là hai lớp khác nhau

Khi ứng dụng Java/Spring gọi Slack Web API, phản hồi có ít nhất hai lớp cần kiểm tra:

1. **HTTP status** cho biết request ở mức giao thức HTTP đã được xử lý như thế nào. Ví dụ, `200` cho biết Slack trả về một HTTP response thành công; `429` cho biết request bị giới hạn tốc độ; `5xx` thường báo lỗi phía máy chủ.
2. **Trường `ok` trong JSON** cho biết Slack API method có thực hiện thao tác được yêu cầu hay không. Với các phương thức Web API thông thường, Slack có thể trả HTTP `200 OK` nhưng JSON chứa `"ok": false` để báo thao tác thất bại.

Vì vậy, chỉ kiểm tra HTTP `200` là chưa đủ để kết luận thông báo đã được gửi. Bộ gửi phải đọc và kiểm tra cả JSON response. Với `chat.postMessage`, chỉ coi lần gửi thành công khi `ok` là `true` và phản hồi có các dữ liệu kết quả cần thiết như `channel` và `ts`.

```mermaid
flowchart TD
    A[Nhận HTTP response từ Slack] --> B{HTTP status?}
    B -->|429| C[Đọc Retry-After và xếp lịch thử lại]
    B -->|5xx hoặc lỗi mạng| D[Phân loại lỗi tạm thời và đánh giá khả năng đã gửi]
    B -->|2xx| E[Đọc và parse JSON]
    B -->|4xx khác| F[Phân loại lỗi HTTP và cấu hình]
    E --> G{JSON có ok=true?}
    G -->|Có| H[Xác nhận kết quả method và lưu channel/ts nếu có]
    G -->|Không| I[Phân loại error; không mặc định retry]
```

## HTTP 200 nhưng JSON báo thất bại

Ví dụ, ứng dụng gọi `chat.postMessage` để gửi cảnh báo tới một channel:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": false,
  "error": "not_in_channel"
}
```

HTTP request đã tới Slack và Slack trả response hợp lệ ở mức HTTP. Tuy nhiên, Slack API không thực hiện thao tác vì bot chưa là thành viên của channel. Nếu ứng dụng chỉ kiểm tra status `200`, nó sẽ ghi nhận nhầm một thông báo thất bại thành công.

Một ví dụ khác:

```json
{
  "ok": false,
  "error": "missing_scope"
}
```

Trường hợp này cho biết token không có scope cần thiết cho phương thức đang gọi. Retry cùng token và cùng request sẽ không tự bổ sung quyền. Nhóm vận hành cần đối chiếu OAuth scope, phê duyệt và trạng thái cài đặt app.

`ok=false` là kết quả ở cấp Slack API method, không nhất thiết là lỗi mạng hoặc lỗi HTTP. Hãy đọc `error` để phân loại nguyên nhân. Không coi tất cả lỗi JSON là cùng một loại và cũng không retry tất cả lỗi theo một chính sách chung.

## HTTP 200 và JSON `ok=true`

Khi thao tác được chấp nhận, phản hồi `chat.postMessage` thường có cấu trúc như sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "message": {
    "text": "Ticket SUP-4821 cần được xử lý"
  }
}
```

Với phương thức này, `ok: true` cho biết Slack đã chấp nhận thao tác đăng thông điệp. `channel` xác định conversation mà Slack đã đăng vào; `ts` là timestamp của thông điệp. Lưu hai giá trị này nếu hệ thống cần cập nhật tiếp vào thread, đối soát kết quả gửi hoặc liên kết sự kiện nguồn với thông điệp Slack.

Phản hồi thành công không chứng minh thành viên đã đọc, nhận thông báo đẩy hoặc xử lý cảnh báo. Nó chỉ xác nhận Slack API đã chấp nhận thao tác theo phản hồi của method. Nếu nghiệp vụ cần xác nhận tiếp nhận, ứng dụng phải xây dựng cơ chế acknowledgement riêng.

Không phải mọi Slack Web API method đều trả cùng một tập trường. Hãy kiểm tra cấu trúc phản hồi riêng của method đang gọi. Với `chat.postMessage`, kiểm tra `channel` và `ts`; với method khác, kiểm tra các trường kết quả được tài liệu method mô tả.

## HTTP 429 và header `Retry-After`

Rate limit thường được Slack biểu diễn bằng HTTP `429 Too Many Requests`. Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": false,
  "error": "rate_limited"
}
```

Trong trường hợp này, status HTTP cho biết request bị giới hạn tốc độ. `Retry-After` cho biết số giây cần chờ trước khi thử lại. Bộ gửi nên:

- Đọc và tuân thủ `Retry-After`; không gửi lại ngay lập tức.
- Đưa công việc vào hàng đợi hoặc scheduler để tránh chặn luồng nghiệp vụ.
- Giới hạn số lần thử, theo dõi số lần throttling và tránh retry đồng loạt.
- Nếu header không có hoặc không đọc được, dùng backoff có giới hạn theo chính sách vận hành, đồng thời ghi nhận bất thường.

Không dùng riêng `ok` để xử lý rate limit. HTTP `429` là tín hiệu quan trọng từ lớp HTTP và cần được ưu tiên trong bộ phân loại response. Không giả định mọi lần `ok=false` đều là rate limit; cũng không giả định mọi HTTP `200` đều là gửi thành công.

## Phân loại phản hồi trước khi quyết định retry

Một bộ gửi tốt phân loại theo cả HTTP status, JSON body và method được gọi. Bảng dưới đây là hướng xử lý điển hình:

| HTTP status / JSON | Ý nghĩa | Hành động thường phù hợp |
|---|---|---|
| `2xx` và `ok: true` | Method đã chấp nhận thao tác | Ghi nhận thành công; lưu `channel`/`ts` với `chat.postMessage` |
| `2xx` và `ok: false`, `missing_scope` | Token thiếu scope | Dừng retry; rà soát scope và quy trình authorize/reinstall |
| `2xx` và `ok: false`, `not_in_channel` | Bot không có mặt trong channel | Kiểm tra channel và membership; yêu cầu mời bot nếu được phép |
| `2xx` và `ok: false`, `channel_not_found` | Đích không tồn tại hoặc token không truy cập được | Kiểm tra channel ID, workspace và quyền truy cập |
| `2xx` và `ok: false`, `invalid_auth`/`token_revoked` | Credential không hợp lệ hoặc bị thu hồi | Dừng retry; kiểm tra secret và trạng thái cài đặt app |
| `2xx` và `ok: false`, lỗi đầu vào như `msg_too_long` | Payload không đáp ứng yêu cầu method | Sửa dữ liệu hoặc định dạng; không gửi lại payload không đổi |
| `429` | Bị giới hạn tốc độ | Chờ theo `Retry-After`, retry có giới hạn |
| `5xx` | Lỗi máy chủ hoặc dịch vụ tạm thời | Có thể retry với backoff và giới hạn; đánh giá khả năng request đã được xử lý |
| Timeout hoặc mất kết nối | Không nhận được response | Kết quả có thể chưa xác định; đối soát trước khi retry để tránh gửi trùng |
| `4xx` khác | Lỗi request, xác thực hoặc chính sách ở lớp HTTP | Đọc response body và sửa nguyên nhân; không mặc định retry |

Các mã lỗi cụ thể phụ thuộc API method và có thể thay đổi. Hãy dựa vào tài liệu Slack API hiện hành và response thực tế của method, thay vì chỉ dựa vào tên lỗi trong bảng ví dụ.

### Vì sao timeout cần được xử lý riêng

Giả sử ứng dụng gửi `chat.postMessage`, Slack đã đăng thông điệp nhưng kết nối bị đứt trước khi response quay lại. Ứng dụng chỉ thấy timeout và không biết chắc Slack đã xử lý request hay chưa. Nếu retry ngay, có thể tạo thông điệp trùng.

Đây là trạng thái **kết quả chưa xác định**, khác với `ok=false` đã được Slack trả về rõ ràng. Với cảnh báo quan trọng, nên gắn event ID từ hệ thống nguồn, lưu trạng thái gửi và đối soát theo chính sách trước khi gửi lại. Có thể cân nhắc trường `client_msg_id` nếu method và trường hợp sử dụng hỗ trợ, nhưng không nên xem nó là bảo đảm exactly-once cho mọi request.

## Kiểm tra phản hồi trong Java/Spring

### Khi dùng Slack SDK for Java

Slack SDK giúp gọi Web API và giải mã phản hồi thành object theo method. Với `chat.postMessage`, cần kiểm tra `isOk()` và đọc `getError()` khi thất bại. Đồng thời xử lý ngoại lệ ở tầng transport/API, vì không phải mọi lỗi đều xuất hiện dưới dạng một response có `ok=false`.

Ví dụ minh họa:

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(messageText)
    );

    if (!response.isOk()) {
        String error = response.getError();
        throw new SlackApiOperationException(error);
    }

    String postedChannel = response.getChannel();
    String messageTs = response.getTs();
    deliveryRepository.markSent(eventId, postedChannel, messageTs);
} catch (IOException e) {
    deliveryRepository.markOutcomeUnknown(eventId);
    throw new SlackTransportException("Unable to receive Slack response", e);
} catch (SlackApiException e) {
    deliveryRepository.markApiFailure(eventId);
    throw new SlackTransportException("Slack API returned an HTTP error", e);
}
```

Đây là ví dụ về các lớp kết quả cần xử lý; chi tiết constructor và phương thức exception có thể khác theo phiên bản Slack SDK đang dùng. Trong triển khai thực tế, cần trích xuất HTTP status và header khi SDK cung cấp, đặc biệt là `Retry-After` cho HTTP `429`. Không gộp mọi ngoại lệ thành lỗi có thể retry.

### Khi tự gọi Web API qua HTTP client

Nếu dùng Spring `RestClient` hoặc HTTP client khác, đừng để xử lý mặc định của client làm mất response body khi Slack trả status ngoài `2xx`. Cần đọc status, headers và body để phân loại. Ví dụ DTO rút gọn cho `chat.postMessage`:

```java
public record SlackPostMessageResponse(
    Boolean ok,
    String error,
    String channel,
    String ts
) {}
```

Dùng `Boolean` cho `ok` giúp phân biệt `false` với trường bị thiếu hoặc JSON không đúng định dạng. Bộ phân loại có thể theo thứ tự:

```java
DeliveryDecision classify(
        int httpStatus,
        HttpHeaders headers,
        SlackPostMessageResponse body) {

    if (httpStatus == 429) {
        return DeliveryDecision.retryAfter(headers.getFirst("Retry-After"));
    }
    if (httpStatus >= 500) {
        return DeliveryDecision.retryableServerError();
    }
    if (httpStatus < 200 || httpStatus >= 300) {
        return DeliveryDecision.httpFailure(httpStatus);
    }
    if (body == null || body.ok() == null) {
        return DeliveryDecision.invalidResponse();
    }
    if (!body.ok()) {
        return DeliveryDecision.apiFailure(body.error());
    }
    if (body.channel() == null || body.ts() == null) {
        return DeliveryDecision.invalidSuccessPayload();
    }
    return DeliveryDecision.sent(body.channel(), body.ts());
}
```

Đoạn code tập trung vào thứ tự phân loại, không phải một implementation hoàn chỉnh. Cần đọc body ngay cả khi status là `4xx` hoặc `5xx` nếu Slack có trả thông tin lỗi; xử lý timeout và lỗi parse riêng; chỉ kiểm tra `channel`/`ts` như trên khi method là `chat.postMessage`. Với method khác, dùng DTO và điều kiện thành công riêng.

## Lưu kết quả gửi và thiết kế retry an toàn

Không nên chỉ ghi một boolean `sent` ngay khi HTTP status là `200`. Một mô hình trạng thái đơn giản có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Sự kiện đã được tiếp nhận, chưa gửi |
| `SENT` | Slack trả `ok: true` và ứng dụng đã lưu thông tin kết quả cần thiết |
| `RETRY_WAIT` | Lỗi tạm thời hoặc rate limit; chờ tới thời điểm được phép thử lại |
| `FAILED_PERMANENT` | Lỗi quyền, cấu hình hoặc payload cần người vận hành sửa |
| `UNKNOWN` | Timeout/mất kết nối khiến ứng dụng chưa biết Slack đã xử lý hay chưa |

Với mỗi lần gửi, lưu event ID, method, đích, thời điểm, số lần thử, HTTP status, API `error` đã làm sạch và kết quả `channel`/`ts` nếu có. Không lưu access token, webhook URL hoặc payload nhạy cảm vào bảng trạng thái/log.

Quy tắc retry nên tách theo nguyên nhân:

- **429:** chờ đúng `Retry-After`, sau đó thử lại trong giới hạn.
- **5xx và lỗi mạng tạm thời:** backoff tăng dần có jitter, giới hạn số lần và theo dõi trạng thái `UNKNOWN` nếu request có thể đã tới Slack.
- **`ok=false` do scope, membership, auth hoặc dữ liệu:** không retry tự động cùng request; chuyển thành lỗi cần sửa cấu hình/quyền hoặc payload.
- **Timeout sau khi gửi:** đối soát theo event ID và quy tắc nghiệp vụ trước khi phát lại, vì có thể đã có thông điệp ở Slack.

Nếu dùng hàng đợi, cần bảo đảm một sự kiện không bị phát lại vô hạn. Khi hết số lần thử, đưa sự kiện vào dead-letter queue hoặc trạng thái cần can thiệp, đồng thời tạo tín hiệu vận hành phù hợp.

## Checklist kiểm thử phản hồi Web API

- [ ] HTTP `200` với `ok: true` được ghi nhận thành công.
- [ ] HTTP `200` với `ok: false` được ghi nhận là lỗi API, không phải thành công.
- [ ] `missing_scope`, `not_in_channel`, `channel_not_found` và lỗi payload được phân loại riêng.
- [ ] HTTP `429` đọc `Retry-After` và không gửi lại trước thời điểm đó.
- [ ] HTTP `5xx` và timeout đi qua chính sách retry có giới hạn.
- [ ] Timeout sau khi request đã gửi được đánh dấu kết quả chưa xác định để tránh gửi trùng.
- [ ] Với `chat.postMessage`, lưu `channel` và `ts` khi `ok: true`.
- [ ] Response body lỗi vẫn được đọc khi HTTP status ngoài `2xx`.
- [ ] Log không chứa token, webhook URL hoặc nội dung nhạy cảm.
- [ ] Kiểm thử bao gồm JSON sai định dạng hoặc thiếu trường `ok`.

## Kết luận

HTTP status và trường `ok` trả lời hai câu hỏi khác nhau. HTTP `200` chỉ cho biết request nhận được response thành công ở lớp HTTP; JSON `ok: false` vẫn có nghĩa Slack API method thất bại. Bộ gửi Java/Spring cần đọc status, headers và JSON body, phân loại lỗi theo nguyên nhân, tôn trọng `Retry-After` khi nhận `429` và xử lý timeout như kết quả chưa xác định. Chỉ đánh dấu `chat.postMessage` thành công khi Slack trả `ok: true` cùng dữ liệu kết quả cần thiết, rồi lưu `channel` và `ts` để đối soát hoặc cập nhật thread.
