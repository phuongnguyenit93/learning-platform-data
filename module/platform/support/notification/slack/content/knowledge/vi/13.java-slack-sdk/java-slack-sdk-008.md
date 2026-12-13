# Phân biệt IOException, SlackApiException và response có ok=false

## Vì sao cần phân biệt ba loại kết quả

Khi ứng dụng Java/Spring gọi Slack Web API bằng Slack SDK for Java, một lần gửi thông báo có thể kết thúc theo ba cách thường gặp: lỗi I/O khiến ứng dụng không nhận được phản hồi đáng tin cậy, lỗi HTTP/API được SDK biểu diễn bằng `SlackApiException`, hoặc Slack trả một response bình thường nhưng trường `ok` là `false`.

Ba trường hợp này khác nhau về nguyên nhân và cách xử lý. Nếu gom tất cả thành một lỗi gửi Slack rồi retry giống nhau, ứng dụng có thể retry vô ích với lỗi quyền, bỏ qua `Retry-After`, hoặc tạo thông điệp trùng khi request đã tới Slack nhưng response bị mất.

Với `chat.postMessage`, cần kiểm tra kết quả ở cả hai lớp:

1. **Lớp HTTP và transport:** request có tới Slack và nhận được HTTP response hay không; status, header và kết nối có vấn đề gì.
2. **Lớp Slack API method:** JSON response có `ok: true` hay `ok: false`; nếu thất bại, trường `error` cho biết nguyên nhân nghiệp vụ.

```mermaid
flowchart TD
    A[Ứng dụng gọi Slack SDK] --> B{Nhận được response?}
    B -->|Không, lỗi I/O| C[IOException]
    B -->|Có, HTTP error| D[SlackApiException]
    B -->|Có, HTTP response bình thường| E[ChatPostMessageResponse]
    E --> F{isOk()?}
    F -->|true| G[Lưu channel và ts, đánh dấu SENT]
    F -->|false| H[Đọc getError và phân loại lỗi API]
    C --> I[Đánh giá kết quả UNKNOWN hoặc lỗi transport]
    D --> J[Đọc HTTP status, header và response body]
```

## `IOException`: lỗi ở tầng I/O hoặc transport

`IOException` cho biết quá trình giao tiếp hoặc đọc/ghi dữ liệu gặp sự cố. Tùy HTTP client và cấu hình SDK, các tình huống có thể gồm:

- Không phân giải được hostname hoặc không kết nối được tới Slack.
- Kết nối bị đóng giữa chừng, reset hoặc lỗi TLS.
- Hết thời gian chờ khi mở kết nối hoặc chờ response.
- Không đọc được response body do kết nối bị ngắt.
- Một lỗi I/O phát sinh trong quá trình xử lý dữ liệu response.

Trong trường hợp này, ứng dụng có thể không có một Slack API response hoàn chỉnh để đọc trường `ok` hoặc `error`. Đừng tự tạo một mã lỗi Slack như `not_in_channel` nếu Slack chưa trả mã đó.

### Timeout không đồng nghĩa Slack chưa nhận request

Một điểm đặc biệt quan trọng với `chat.postMessage`: request có thể đã tới Slack và Slack đã đăng message, nhưng kết nối bị ngắt trước khi ứng dụng nhận response. Ứng dụng nhìn thấy `IOException` hoặc timeout trong khi thông điệp có thể đã xuất hiện trong channel.

Do đó, timeout sau khi gửi phải được xem là **kết quả chưa xác định** cho tới khi đối soát được. Nếu retry ngay, người nhận có thể nhận hai cảnh báo giống nhau.

Nên lưu trạng thái gửi như `UNKNOWN`, gắn request với event ID của hệ thống nguồn và đối soát theo chính sách trước khi phát lại. Nếu method hỗ trợ `client_msg_id`, có thể sử dụng một mã ổn định cho lần gửi tương ứng; tuy nhiên không xem trường này là bảo đảm exactly-once cho mọi tình huống.

### Ví dụ bắt `IOException`

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(messageText)
    );

    // Kiểm tra response.isOk() ở đây.
} catch (IOException e) {
    deliveryRepository.markUnknown(eventId);
    logger.warn("Không nhận được phản hồi I/O từ Slack cho event {}", eventId, e);
}
```

Đoạn code minh họa việc đánh dấu trạng thái chưa xác định. Với lỗi xảy ra chắc chắn trước khi request được gửi, ứng dụng có thể phân loại thành lỗi kết nối có thể thử lại; nhưng không nên suy luận điều đó chỉ từ loại exception. Cần xem giai đoạn thất bại, HTTP client và thông tin quan sát được.

Không ghi token, header `Authorization`, webhook URL hoặc toàn bộ payload nhạy cảm vào log exception. Nếu logger ghi stack trace, bảo đảm HTTP client không đưa credential vào exception message hoặc request URL.

## `SlackApiException`: SDK nhận được lỗi ở lớp HTTP/API

`SlackApiException` được Slack SDK for Java sử dụng để biểu diễn một phản hồi HTTP/API mà SDK không thể xử lý như một lời gọi thành công thông thường. Trong cách dùng phổ biến, exception giữ thông tin về HTTP response để ứng dụng có thể xem status, header và body.

Ví dụ, Slack có thể trả HTTP `429 Too Many Requests` khi ứng dụng vượt rate limit. SDK có thể ném `SlackApiException` thay vì trả về một response object của method. Khi đó, cần kiểm tra response đính kèm exception để đọc HTTP status và `Retry-After`.

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(messageText)
    );
    handleMethodResponse(response);
} catch (SlackApiException e) {
    // Kiểm tra HTTP status, headers và body từ response gắn với exception.
    // Với HTTP 429, đọc Retry-After trước khi lên lịch retry.
    handleHttpApiFailure(e);
} catch (IOException e) {
    handleTransportFailure(e);
}
```

Tên accessor và kiểu response cụ thể phụ thuộc phiên bản Slack SDK đang sử dụng. Hãy kiểm tra API của phiên bản đã pin để lấy response từ `SlackApiException`; không giả định exception luôn chứa cùng cấu trúc hoặc cùng header trong mọi phiên bản.

### Phân loại theo HTTP status

Khi có raw response, hãy đọc status trước rồi mới quyết định hành động:

| HTTP status | Ý nghĩa thường gặp | Hành động |
|---|---|---|
| `429` | Slack giới hạn tốc độ | Đọc `Retry-After`, đưa yêu cầu vào hàng đợi và thử lại sau thời gian đó |
| `5xx` | Lỗi tạm thời phía dịch vụ hoặc gateway | Retry có giới hạn với backoff; với thao tác gửi, đánh giá nguy cơ kết quả chưa xác định |
| `401` hoặc `403` | Xác thực hoặc quyền truy cập bị từ chối ở lớp HTTP | Kiểm tra token, cài đặt app, scope và chính sách workspace; không retry liên tục |
| `400` | Request không hợp lệ hoặc dữ liệu không đáp ứng yêu cầu endpoint | Kiểm tra body và tham số; sửa request trước khi gửi lại |
| Status khác | Phản hồi HTTP không như mong đợi | Ghi nhận status và response đã làm sạch; đối chiếu tài liệu method và SDK |

Slack Web API có thể trả thêm JSON body giải thích lỗi. Khi chẩn đoán, hãy giữ lại mã lỗi và nội dung cần thiết đã được làm sạch, nhưng không ghi token hoặc dữ liệu khách hàng vào log. Đối với `429`, header `Retry-After` là căn cứ để lên lịch thử lại; không thay bằng một vòng retry ngay lập tức.

## Response có `ok=false`: lời gọi method thất bại dù SDK trả object

Slack Web API thường dùng trường `ok` trong JSON để thể hiện kết quả của method. Với nhiều lỗi nghiệp vụ, Slack vẫn trả HTTP `200 OK` nhưng body có `ok: false`. Khi đó, SDK có thể giải mã body thành response object, ví dụ `ChatPostMessageResponse`, và không ném `SlackApiException`.

Ví dụ bot chưa tham gia channel:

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

HTTP status thành công chỉ cho biết Slack trả một response hợp lệ ở tầng HTTP. Thao tác đăng thông điệp không thành công. Ứng dụng phải kiểm tra `response.isOk()` và đọc `response.getError()`.

### Ví dụ kiểm tra response object

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(messageText)
);

if (!response.isOk()) {
    String error = response.getError();
    handleSlackMethodError(error);
    return;
}

deliveryRepository.markSent(
    eventId,
    response.getChannel(),
    response.getTs()
);
```

Với `chat.postMessage`, chỉ đánh dấu `SENT` sau khi `isOk()` là `true`. Lưu `channel` và `ts` Slack trả về để có thể cập nhật thread, chỉnh sửa hoặc thu hồi đúng thông điệp về sau. Không đánh dấu thành công chỉ vì method không ném exception.

### Một số lỗi `ok=false` thường gặp

| `error` | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `missing_scope` | Token thiếu OAuth scope cho method | Rà soát scope, phê duyệt và authorize/reinstall app theo quy trình |
| `not_in_channel` | Bot chưa là thành viên channel đích | Xác minh channel và yêu cầu mời bot nếu chính sách cho phép |
| `channel_not_found` | Channel ID sai, workspace không khớp hoặc token không truy cập được | Kiểm tra cấu hình đích và workspace của token |
| `invalid_auth` hoặc `token_revoked` | Token không hợp lệ hoặc bị thu hồi | Kiểm tra secret và trạng thái cài đặt app; không retry bằng cùng credential |
| `msg_too_long` | Nội dung vượt giới hạn | Rút gọn hoặc chia nội dung theo thiết kế; không gửi lại payload không đổi |
| `invalid_blocks` | Block Kit payload sai schema hoặc cấu trúc | Kiểm tra payload, loại block và giới hạn của Slack |
| `is_archived` | Channel đã lưu trữ | Chọn đích đang hoạt động theo chính sách định tuyến |

Các mã lỗi phụ thuộc method và có thể thay đổi. Dùng tài liệu Slack API cho method cụ thể làm nguồn đối chiếu; bảng trên là ví dụ để phân loại, không phải danh sách đầy đủ.

Lỗi quyền, channel hoặc payload thường không tự hết sau vài giây. Không retry tự động các lỗi này với cùng request. Hãy sửa nguyên nhân hoặc chuyển tới người vận hành.

## So sánh ba trường hợp

| Dấu hiệu | `IOException` | `SlackApiException` | Response `ok=false` |
|---|---|---|---|
| Có response Slack hoàn chỉnh không? | Thường không; có thể kết nối bị gián đoạn trước khi đọc xong | Thường có raw HTTP response đi kèm exception | Có response object của method |
| Cách nhận biết | Java exception ở tầng I/O | Java exception của Slack SDK | `response.isOk()` trả `false` |
| Nơi lấy thông tin lỗi | Exception và thông tin transport có sẵn | HTTP status, headers, body trong response gắn với exception | `response.getError()` |
| Ví dụ | DNS, TLS, timeout, connection reset | HTTP 429 hoặc lỗi HTTP không thành công | `missing_scope`, `not_in_channel`, `invalid_blocks` |
| Có nên retry ngay? | Không; đánh giá request đã tới Slack chưa | Không; dựa vào status và `Retry-After` | Thường không; sửa quyền, đích hoặc payload trước |

Điểm cần nhớ: `SlackApiException` không phải tên gọi chung cho mọi `ok=false`. Một lỗi method được trả trong JSON với HTTP `200` thường nằm trong response object; một lỗi HTTP có thể được SDK ném thành exception. Phải đọc đúng lớp kết quả.

## Xây dựng một gateway gửi Slack có phân loại lỗi

Trong ứng dụng Spring, nên gom lời gọi SDK và việc phân loại kết quả vào một gateway. Service nghiệp vụ không nên phải hiểu chi tiết mọi loại exception của HTTP client.

Một kết quả nội bộ có thể gồm các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| `SENT` | Slack trả `ok=true`; lưu channel và timestamp |
| `RETRY_WAIT` | Lỗi tạm thời hoặc rate limit; đã xác định thời điểm thử lại |
| `FAILED_PERMANENT` | Lỗi quyền, cấu hình hoặc payload cần sửa |
| `UNKNOWN` | Không rõ Slack đã thực hiện thao tác hay chưa, thường sau timeout hoặc mất response |

Ví dụ gateway rút gọn:

```java
public DeliveryResult send(String eventId, String channelId, String text) {
    try {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            return classifyMethodError(response.getError());
        }

        return DeliveryResult.sent(response.getChannel(), response.getTs());
    } catch (SlackApiException e) {
        return classifyHttpFailure(e);
    } catch (IOException e) {
        return DeliveryResult.unknown(eventId);
    }
}
```

Đây là khung minh họa; các hàm `classifyMethodError` và `classifyHttpFailure` cần đọc mã lỗi, status và header phù hợp với phiên bản SDK. Trong triển khai thực tế, không nên biến mọi `IOException` thành retryable hoặc mọi `SlackApiException` thành lỗi vĩnh viễn. Hãy phân loại theo giai đoạn request và khả năng thao tác đã được Slack thực hiện.

### Chính sách retry

- **HTTP 429:** tuân thủ `Retry-After`; dùng hàng đợi hoặc scheduler, giới hạn số lần thử và tránh nhiều worker retry cùng lúc.
- **HTTP 5xx:** có thể retry với exponential backoff và jitter; với `chat.postMessage`, cân nhắc khả năng Slack đã xử lý request trước khi lỗi xảy ra.
- **Lỗi kết nối trước khi gửi:** có thể thử lại theo backoff nếu biết chắc request chưa rời client.
- **Timeout hoặc connection reset sau khi gửi:** đánh dấu `UNKNOWN`, đối soát bằng event ID hoặc quy trình nghiệp vụ trước khi gửi lại.
- **`ok=false` do scope, membership, auth hoặc payload:** không retry request không đổi; sửa cấu hình, quyền, đích hoặc nội dung.

Đặt giới hạn số lần thử và thời gian tối đa giữ một sự kiện trong hàng đợi. Khi hết giới hạn, chuyển sang dead-letter queue hoặc trạng thái cần can thiệp, kèm cảnh báo vận hành phù hợp.

## Ghi log và quan sát lỗi an toàn

Log nên giúp xác định loại lỗi mà không biến credential hoặc nội dung nhạy cảm thành dữ liệu quan sát.

Nên ghi:

- Event ID hoặc correlation ID của hệ thống nguồn.
- Slack API method, workspace ID và channel ID đã được phép ghi nhận.
- Nhóm kết quả: `IO_ERROR`, `HTTP_ERROR`, `API_ERROR`, `SENT` hoặc `UNKNOWN`.
- HTTP status, mã `error` đã làm sạch và thời điểm `Retry-After` nếu có.
- Số lần thử, thời gian xử lý và trạng thái cuối cùng.

Không ghi bot token, user token, Signing Secret, Incoming Webhook URL, header `Authorization`, `response_url` hoặc payload có dữ liệu cá nhân. Nếu cần lưu response body để chẩn đoán, chỉ lưu phần đã lọc và giới hạn quyền truy cập cùng thời hạn lưu giữ.

## Kiểm thử ba loại kết quả

Unit test nên mô phỏng từng loại kết quả để chứng minh gateway không nhầm lỗi transport với lỗi nghiệp vụ.

| Kịch bản kiểm thử | Kết quả mong đợi |
|---|---|
| SDK trả `ChatPostMessageResponse` với `ok=true` | Ghi `SENT`, lưu `channel` và `ts` |
| SDK trả response `ok=false`, `missing_scope` | Ghi lỗi cấu hình/quyền; không retry tự động |
| SDK trả response `ok=false`, `not_in_channel` | Ghi lỗi đích/membership; yêu cầu xử lý cấu hình |
| SDK ném `SlackApiException` với HTTP 429 | Đọc `Retry-After`, chuyển `RETRY_WAIT` |
| SDK ném `SlackApiException` với HTTP 5xx | Áp dụng backoff có giới hạn và xem xét trạng thái chưa xác định |
| SDK ném `IOException` trước khi request được gửi | Ghi lỗi transport; retry theo chính sách phù hợp |
| SDK ném `IOException` sau khi request có thể đã tới Slack | Ghi `UNKNOWN`, đối soát trước khi gửi lại |
| Response JSON thiếu `ok` hoặc không parse được | Ghi lỗi response không hợp lệ; không đánh dấu `SENT` |
| Log exception có header Authorization | Test phải thất bại; credential phải được redact |

Nên dùng mock `MethodsClient` hoặc gateway interface trong unit test để kiểm soát response và exception. Bổ sung integration test trên workspace staging để xác minh token, scope, channel, rate limit và response thực tế của phiên bản SDK đang dùng.

## Checklist khi xử lý lỗi Slack SDK

- [ ] Kiểm tra `response.isOk()` sau mỗi lời gọi method có trả response object.
- [ ] Đọc `response.getError()` khi `ok=false`; không coi HTTP 200 là thành công nghiệp vụ.
- [ ] Bắt và phân loại `SlackApiException`; kiểm tra HTTP status, headers và body.
- [ ] Đọc `Retry-After` khi Slack trả HTTP 429.
- [ ] Bắt `IOException` và phân biệt lỗi kết nối chắc chắn chưa gửi với timeout có kết quả chưa xác định.
- [ ] Không retry vô hạn lỗi scope, auth, membership, channel hoặc payload.
- [ ] Chỉ đánh dấu `chat.postMessage` thành công sau `ok=true`; lưu `channel` và `ts`.
- [ ] Có event ID/correlation ID và trạng thái `UNKNOWN` để tránh gửi trùng sau timeout.
- [ ] Không ghi token, webhook URL, Signing Secret hoặc dữ liệu nhạy cảm vào log.
- [ ] Kiểm thử riêng cả ba nhánh: IOException, SlackApiException và `ok=false`.

## Kết luận

`IOException` phản ánh sự cố I/O hoặc transport và có thể khiến kết quả gửi chưa xác định. `SlackApiException` cho biết SDK nhận được phản hồi HTTP/API cần xử lý như lỗi, chẳng hạn HTTP 429 hoặc 5xx; cần đọc response đính kèm để biết status và header. Response có `ok=false` là kết quả thất bại ở cấp Slack method, thường được trả dưới dạng object dù HTTP status là 200; phải đọc `getError()` và sửa nguyên nhân. Phân biệt đúng ba trường hợp giúp ứng dụng Java/Spring retry có kiểm soát, tránh gửi trùng, lưu trạng thái chính xác và chẩn đoán sự cố Slack rõ ràng.
