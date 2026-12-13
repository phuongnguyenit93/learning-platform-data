# Kiểm tra Web API HTTP 200 nhưng ok=false

Khi gọi Slack Web API, HTTP status và kết quả nghiệp vụ của method là hai lớp tín hiệu khác nhau. Một response HTTP 200 chỉ cho biết request đã được xử lý ở tầng HTTP; JSON body vẫn có thể chứa `"ok": false` cùng error code như `channel_not_found`, `missing_scope` hoặc `invalid_blocks`. Nếu sender chỉ kiểm tra status 200 rồi đánh dấu delivery thành công, hệ thống sẽ ghi nhận sai, không retry hoặc không báo lỗi dù Slack chưa thực hiện thao tác.

Với SUPPORT_NOTIFICATION_SLACK trong Java/Spring, cần kiểm tra cả HTTP transport result lẫn trường `ok` của Slack Web API. Khi dùng Java Slack SDK, kiểm tra `response.isOk()` và đọc `response.getError()` khi thất bại. Kiểm thử phải chứng minh trường hợp HTTP 200 nhưng `ok=false` được phân loại là API failure, không phải delivery success; đồng thời phân biệt với HTTP 429, HTTP 5xx, lỗi mạng và response body không hợp lệ.

## 1. Hai lớp kết quả của một Slack API call

Một lời gọi Web API có thể có các kết quả khác nhau:

| HTTP status | JSON `ok` | Ý nghĩa | Cách ứng dụng xử lý |
|---|---|---|---|
| 200 | `true` | Slack chấp nhận thao tác ở cấp method | Đánh dấu accepted và lưu message reference nếu có |
| 200 | `false` | HTTP request tới được Slack nhưng method báo lỗi | Đọc `error`, phân loại và ghi nhận failure |
| 429 | Có thể không có JSON chuẩn | Slack rate-limit request | Đọc `Retry-After`, schedule retry |
| 5xx | Có thể có body lỗi hoặc không | Lỗi phía server/gateway | Retry có giới hạn theo policy |
| Không có HTTP response | Không có body | Timeout, DNS, TLS hoặc lỗi kết nối | Xử lý kết quả chưa xác định và retry theo mức an toàn |
| 200 | Thiếu `ok` hoặc body sai schema | Response không đúng contract mong đợi | Không tự coi là thành công; ghi protocol/parse error |

Ví dụ response lỗi ở tầng Slack API:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{
  "ok": false,
  "error": "channel_not_found"
}
~~~

HTTP 200 trong ví dụ chỉ là kết quả transport. Slack chưa đăng message vì method trả `ok=false`. Ứng dụng phải giữ delivery ở trạng thái thất bại và phân loại error code.

Ví dụ response thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1734000000.000100"
}
~~~

Ngay cả khi `ok=true`, không nên diễn giải nó là người dùng đã đọc message. Đây là xác nhận Slack chấp nhận method và trả về message reference; delivery semantics của ứng dụng nên dùng trạng thái như `ACCEPTED_BY_SLACK`, không dùng `READ_BY_USER`.

## 2. Những nguyên nhân phổ biến khiến ok=false

Slack trả error code trong body để chỉ ra nguyên nhân method không thực hiện được. Một số ví dụ thường gặp:

| Error code | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `channel_not_found` | Channel ID không tồn tại, sai workspace hoặc app không thể truy cập | Kiểm tra installation, workspace mapping và channel ID |
| `not_in_channel` | Bot chưa tham gia conversation cần gửi | Mời bot vào channel hoặc điều chỉnh destination |
| `missing_scope` | Token thiếu OAuth scope cần thiết | Kiểm tra loại token và grant; yêu cầu admin cấp quyền |
| `invalid_auth` | Credential không hợp lệ | Resolve token đúng installation và kiểm tra credential |
| `token_revoked` | Token đã bị thu hồi | Đánh dấu installation cần reauthorization |
| `invalid_blocks` | Block Kit payload không hợp lệ | Sửa schema hoặc giới hạn block |
| `invalid_arguments` | Tham số method không hợp lệ | Kiểm tra request builder và dữ liệu đầu vào |
| `is_archived` | Conversation đã được archive | Chọn destination còn hoạt động |
| `cant_post_message` | Chính sách hoặc quyền conversation không cho phép gửi | Kiểm tra quyền và loại conversation |

Đây là ví dụ, không phải danh sách đầy đủ cho mọi method. Error code và khả năng phục hồi phụ thuộc API method, loại token, workspace và cấu hình Slack. Không viết một nhánh xử lý duy nhất cho tất cả lỗi `ok=false`.

Một số response có thể kèm metadata như `response_metadata`, warning hoặc thông tin chẩn đoán khác. Chỉ dùng trường mà method thực sự cung cấp; không giả định mọi lỗi đều có `needed`, `provided` hoặc cùng cấu trúc metadata.

## 3. Đọc response bằng Java Slack SDK

Java Slack SDK chuyển JSON response của method thành response model. Với `chat.postMessage`, kiểm tra `isOk()` trước khi đọc kết quả thành công:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Có cảnh báo mới cần kiểm tra.")
);

if (!response.isOk()) {
    String errorCode = response.getError();
    throw new SlackDeliveryException(errorCode);
}

String messageTimestamp = response.getTs();
String postedChannel = response.getChannel();
~~~

Không dùng HTTP 200 do HTTP client trả về để thay cho `response.isOk()`. Khi SDK parse một response body có `ok=false`, response object vẫn có thể được trả về bình thường; caller cần kiểm tra trạng thái method.

Với nhiều API method, mỗi response class có các trường kết quả riêng. Ví dụ `chat.postMessage` có thể trả `channel` và `ts`; một method khác có thể trả user, view hoặc resource reference khác. Chỉ đọc trường thành công sau khi xác nhận `isOk()`.

### Tách kết quả gửi khỏi exception

Trong hệ thống delivery, có thể chuẩn hóa kết quả:

~~~java
public record SlackDeliveryResult(
    boolean accepted,
    String errorCode,
    String channelId,
    String messageTs
) {
    public static SlackDeliveryResult accepted(
        String channelId,
        String messageTs
    ) {
        return new SlackDeliveryResult(true, null, channelId, messageTs);
    }

    public static SlackDeliveryResult rejected(String errorCode) {
        return new SlackDeliveryResult(false, errorCode, null, null);
    }
}
~~~

Sender chỉ đánh dấu accepted khi Slack response có `ok=true`:

~~~java
public SlackDeliveryResult postMessage(
    MethodsClient methods,
    String channelId,
    String text
) throws IOException, SlackApiException {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text)
    );

    if (!response.isOk()) {
        return SlackDeliveryResult.rejected(response.getError());
    }

    return SlackDeliveryResult.accepted(
        response.getChannel(),
        response.getTs()
    );
}
~~~

Ví dụ tập trung vào response ở cấp Slack method. Các exception do transport/SDK ném ra vẫn cần được xử lý ở lớp caller; chúng không giống response JSON `ok=false`. Tùy phiên bản SDK và HTTP client, chữ ký exception cụ thể có thể khác, nên điều chỉnh theo dependency đang dùng.

## 4. Không đánh đồng ok=false với HTTP exception

Có ba nhánh chính cần tách:

1. **API-level rejection:** có HTTP response và JSON `ok=false`. Đọc `error` để biết Slack từ chối method vì sao.
2. **HTTP/transport failure:** status ngoài 2xx, timeout, DNS/TLS hoặc lỗi socket. Có thể không có Slack error code trong JSON.
3. **Parsing/protocol failure:** response body không phải JSON hợp lệ, thiếu trường `ok` hoặc không phù hợp schema mong đợi.

Nếu dùng SDK, API-level rejection thường nằm trong response object; HTTP/transport failure có thể xuất hiện dưới dạng exception. Không bắt mọi exception rồi trả `accepted=true` chỉ vì một request đã được tạo.

Một classifier nội bộ có thể biểu diễn các trạng thái:

| Kết quả nội bộ | Điều kiện | Trạng thái delivery gợi ý |
|---|---|---|
| `ACCEPTED_BY_SLACK` | HTTP 2xx và `ok=true` | `SENT` hoặc `ACCEPTED` |
| `SLACK_API_REJECTED` | HTTP 200 và `ok=false` | `FAILED` hoặc `RETRY_WAIT` tùy error code |
| `RATE_LIMITED` | HTTP 429 | `RETRY_WAIT` theo `Retry-After` |
| `HTTP_SERVER_ERROR` | HTTP 5xx | `RETRY_WAIT` có giới hạn |
| `TRANSPORT_UNKNOWN` | Timeout hoặc mất kết nối sau khi gửi | `UNKNOWN` để đối soát |
| `INVALID_RESPONSE` | Body không parse được hoặc thiếu contract field | `FAILED_PROTOCOL` và điều tra adapter |

Trạng thái nội bộ có thể khác tên, nhưng cần giữ ranh giới giữa Slack đã chấp nhận, Slack từ chối và ứng dụng không xác định được kết quả.

## 5. Phân loại ok=false trước khi quyết định retry

`ok=false` không đồng nghĩa tất cả lỗi đều permanent, nhưng cũng không có nghĩa cứ retry là sẽ thành công. Hãy ánh xạ error code vào policy:

| Error code/nhóm | Retry payload cũ? | Hành động |
|---|---|---|
| `channel_not_found`, `not_in_channel` | Không retry liên tục | Sửa channel mapping hoặc membership |
| `missing_scope` | Không retry đến khi quyền thay đổi | Reauthorize installation và xác minh scope |
| `invalid_auth`, `token_revoked` | Không retry liên tục | Refresh nếu token hết hạn theo rotation; nếu revoke thì reauthorize |
| `invalid_blocks`, `invalid_arguments` | Không retry payload cũ | Sửa payload hoặc method arguments |
| `is_archived` | Không retry liên tục | Chọn conversation đang hoạt động |
| Error code tạm thời được method xác định | Có giới hạn | Backoff theo policy và kiểm tra response contract |
| Error code không nhận diện | Mặc định không retry mù | Ghi nhận, đưa vào điều tra hoặc policy fallback rõ ràng |

HTTP 429 là trường hợp riêng vì Slack cung cấp `Retry-After`; không cố suy ra 429 chỉ từ chuỗi `error` trong một response HTTP 200. Nếu method trả một error code có vẻ tạm thời trong JSON `ok=false`, chỉ retry khi tài liệu method và policy của ứng dụng xác nhận đó là lỗi có thể phục hồi.

## 6. Kiểm thử đơn vị cho HTTP 200 nhưng ok=false

Unit test quan trọng nhất là chứng minh sender không đánh dấu thành công khi SDK trả response có `isOk() == false`.

Để tránh mock trực tiếp một lambda request khó kiểm soát, có thể bọc `MethodsClient` sau một port nhỏ:

~~~java
public interface SlackMessageApi {
    ChatPostMessageResponse postMessage(String channelId, String text)
        throws Exception;
}

public class SlackMessageApiAdapter implements SlackMessageApi {
    private final MethodsClient methods;

    public SlackMessageApiAdapter(MethodsClient methods) {
        this.methods = methods;
    }

    @Override
    public ChatPostMessageResponse postMessage(String channelId, String text)
        throws Exception {
        return methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );
    }
}
~~~

Sau đó test sender với mock port:

~~~java
@Test
void http200WithOkFalseIsNotMarkedAsDelivered() throws Exception {
    ChatPostMessageResponse rejected = ChatPostMessageResponse.builder()
        .ok(false)
        .error("channel_not_found")
        .build();

    when(slackMessageApi.postMessage("C012ABCDEF", "Alert"))
        .thenReturn(rejected);

    SlackDeliveryResult result =
        sender.send("C012ABCDEF", "Alert");

    assertFalse(result.accepted());
    assertEquals("channel_not_found", result.errorCode());
    verify(slackMessageApi).postMessage("C012ABCDEF", "Alert");
}
~~~

Test này tập trung vào logic ứng dụng. Nó không chứng minh JSON được parse đúng từ HTTP; cần thêm contract test hoặc adapter test cho tầng HTTP.

## 7. Contract test cho response body

Contract test xác nhận parser/adapter hiểu đúng response Slack. Với một HTTP client adapter tự quản lý, có thể dùng WireMock hoặc MockWebServer để giả lập Slack endpoint:

~~~java
stubFor(post(urlEqualTo("/api/chat.postMessage"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "ok": false,
              "error": "missing_scope"
            }
            """)));
~~~

Assertions cần xác nhận:

- Adapter ghi nhận HTTP status là 200.
- JSON parser đọc `ok` thành false.
- Error code là `missing_scope`.
- Kết quả chuẩn hóa là `SLACK_API_REJECTED`.
- Sender không lưu `channel` hoặc `ts` như message đã được tạo.
- Delivery record không chuyển sang trạng thái `SENT`.

Nếu ứng dụng dùng trực tiếp Java Slack SDK, có thể kiểm tra response model bằng unit test và bổ sung test tích hợp adapter/SDK theo cơ chế cấu hình endpoint của phiên bản đang dùng. Không giả định mọi phiên bản SDK đều có cùng cách thay endpoint; tránh hardcode một API cấu hình không tồn tại trong dependency.

### Bộ fixture response nên có

Lưu fixture nhỏ, không chứa credential thật:

~~~json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1734000000.000100"
}
~~~

~~~json
{
  "ok": false,
  "error": "channel_not_found"
}
~~~

~~~json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
~~~

Fixture có `needed` và `provided` chỉ là ví dụ response có metadata bổ sung; parser không được yêu cầu các trường đó xuất hiện trong mọi lỗi.

## 8. Kiểm tra response thiếu ok hoặc JSON sai

Một response HTTP 200 không có trường `ok` không nên được coi là success chỉ vì status là 2xx. Nếu adapter tự parse JSON, hãy fail closed:

- `ok` là boolean true: method success.
- `ok` là boolean false: method rejection, đọc error code nếu có.
- `ok` bị thiếu, null hoặc không phải boolean: invalid response.
- Body rỗng hoặc JSON malformed: parse/protocol failure.

Ví dụ logic parser:

~~~java
JsonNode root = objectMapper.readTree(responseBody);
JsonNode okNode = root.get("ok");

if (okNode == null || !okNode.isBoolean()) {
    return SlackApiOutcome.invalidResponse("missing_or_invalid_ok");
}

if (!okNode.booleanValue()) {
    String error = root.path("error").asText("unknown_slack_error");
    return SlackApiOutcome.rejected(error);
}

return SlackApiOutcome.accepted();
~~~

Đoạn parser minh họa cho Web API JSON envelope. Không dùng nguyên parser này cho Incoming Webhook, vì webhook response contract khác và thường trả body dạng text. Giữ parser theo transport để không diễn giải nhầm response.

## 9. Kiểm thử HTTP status và body theo ma trận

Nên có một test matrix để không bỏ sót trường hợp:

| Trường hợp | HTTP status | Body/header | Kỳ vọng |
|---|---:|---|---|
| Thành công | 200 | `ok=true` | Accepted; lưu message reference |
| Lỗi API | 200 | `ok=false`, error có giá trị | Rejected; phân loại error |
| Thiếu trường contract | 200 | Không có `ok` | Invalid response; không accepted |
| Sai JSON | 200 | Body malformed | Parse failure; không accepted |
| Rate limit | 429 | `Retry-After: 30` | Schedule retry không sớm hơn 30 giây |
| Server error | 500/503 | Body có thể không chuẩn | Retry giới hạn |
| Unauthorized HTTP | 401/403 | Body tùy gateway/API | Credential/config failure; không retry mù |
| Timeout | Không có response | Socket timeout | Unknown nếu request có thể đã tới Slack |
| Connection refused | Không có response | Lỗi kết nối trước khi gửi | Có thể retry theo policy |

Không suy ra trạng thái chỉ từ body hoặc chỉ từ status. Classifier cần dùng cả hai cùng transport exception. Với HTTP 429, ưu tiên `Retry-After`; với HTTP 200 và `ok=false`, ưu tiên error code và không schedule retry mặc định.

## 10. Kiểm thử delivery state và persistence

Lỗi `ok=false` phải được phản ánh đúng trong outbox/delivery history:

1. Sender nhận response `ok=false`.
2. Kết quả được chuẩn hóa thành API rejection với error code.
3. Policy quyết định `FAILED`, `REAUTH_REQUIRED`, `RETRY_WAIT` hoặc trạng thái phù hợp.
4. Transaction cập nhật attempt count, last error và timestamp.
5. Không lưu `message_ts` hoặc đánh dấu `SENT` nếu Slack không trả success.
6. Metric tăng counter API failure, không tăng success counter.
7. Log ghi correlation ID, method và error code đã làm sạch.

Ví dụ test service với Mockito:

~~~java
@Test
void apiRejectionUpdatesDeliveryAsFailed() throws Exception {
    when(slackMessageApi.postMessage(anyString(), anyString()))
        .thenReturn(ChatPostMessageResponse.builder()
            .ok(false)
            .error("invalid_blocks")
            .build());

    deliveryService.deliver(pendingNotification);

    verify(deliveryRepository).markFailed(
        eq(pendingNotification.id()),
        eq("invalid_blocks")
    );
    verify(deliveryRepository, never()).markSent(
        any(), anyString(), anyString()
    );
}
~~~

Các method repository ở ví dụ là interface nội bộ. Trong dự án thật, assertion có thể kiểm tra trạng thái sau transaction bằng repository test thay vì verify lời gọi mock. Mục tiêu là bảo đảm failure không bị ghi thành success.

## 11. Không để log làm lộ response hoặc payload nhạy cảm

Khi điều tra `ok=false`, log đủ để xác định lỗi nhưng không serialize toàn bộ request/response:

Nên ghi:

- `notification_id` và correlation ID.
- Slack method và transport.
- HTTP status, `ok` và error code.
- Tenant/installation reference đã được phép log.
- Template version, số block và payload size.
- Attempt count và trạng thái delivery.

Không ghi:

- Bot token, user token, app token hoặc refresh token.
- Signing secret và client secret.
- Incoming Webhook URL hoặc `response_url`.
- Payload đầy đủ có thể chứa thông tin khách hàng.
- Header authorization hoặc cookie.

Nếu Slack trả metadata chẩn đoán, chỉ log những trường đã allowlist và đã redacted. Error code thường đủ để phân loại; nội dung chi tiết chỉ lưu ở nơi có kiểm soát truy cập khi thực sự cần.

## 12. Kiểm thử bằng Slack workspace thử nghiệm

Mock và contract test bắt được phần lớn lỗi parser/classifier, nhưng integration test vẫn hữu ích để xác nhận token, scope, channel và cấu hình Slack thực tế.

Một kịch bản an toàn:

1. Dùng Slack workspace thử nghiệm và bot token của installation thử nghiệm.
2. Gửi một message hợp lệ tới channel mà bot đã tham gia; xác nhận `ok=true`.
3. Dùng một destination không hợp lệ hoặc token thiếu quyền trong môi trường thử nghiệm để quan sát error response phù hợp.
4. Xác nhận ứng dụng ghi nhận API rejection dù HTTP response có thể là 200.
5. Khôi phục channel/scope đúng và gửi lại bằng delivery mới hoặc replay có kiểm soát.
6. Kiểm tra delivery history, metric và log không ghi credential.

Không cố tình thu hồi token production hoặc gửi payload lỗi vào channel vận hành để kiểm thử. Các fixture HTTP 200/`ok=false` nên được kiểm tra bằng mock server; integration test thật chỉ cần đại diện cho cấu hình và quyền.

## 13. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ kiểm tra HTTP 200 | `ok=false` bị ghi thành success | Kiểm tra `response.isOk()` |
| Chỉ kiểm tra exception | API rejection bị bỏ qua vì SDK trả response object bình thường | Kiểm tra response model sau mỗi method |
| Đọc `ts` trước khi xác nhận `ok` | Lưu message reference rỗng hoặc không hợp lệ | Chỉ đọc success fields khi `ok=true` |
| Retry mọi `ok=false` | Tạo request lỗi lặp lại | Phân loại error code và retry policy |
| Coi HTTP 429 giống HTTP 200 `ok=false` | Bỏ lỡ `Retry-After` | Xử lý status 429 ở transport layer |
| Coi timeout là chắc chắn thất bại | Có thể gửi duplicate nếu Slack đã nhận request | Dùng trạng thái UNKNOWN và đối soát |
| Coi body thiếu `ok` là success | Chấp nhận response sai contract | Fail closed thành invalid response |
| Dùng chung parser cho Web API và webhook | Diễn giải sai response text của webhook | Tách adapter theo transport |
| Log toàn bộ response | Có thể lộ dữ liệu nhạy cảm | Allowlist trường chẩn đoán |

## 14. Checklist kiểm tra HTTP 200 nhưng ok=false

- Test có response HTTP 200 với JSON `ok=false`.
- Sender kiểm tra `response.isOk()` thay vì chỉ dựa vào HTTP status.
- Error code được giữ lại trong delivery result và attempt history.
- Không lưu channel/ts như message thành công khi `ok=false`.
- Không tăng success metric hoặc chuyển trạng thái `SENT`.
- Retry policy phân loại `missing_scope`, `invalid_auth`, `channel_not_found`, `invalid_blocks` và lỗi khác.
- HTTP 429 được kiểm tra riêng và tôn trọng `Retry-After`.
- HTTP 5xx, timeout và lỗi kết nối có trạng thái khác API rejection.
- Body thiếu `ok`, sai kiểu hoặc JSON malformed bị fail closed.
- Web API và Incoming Webhook dùng parser phù hợp với từng response contract.
- Unit test, contract test và integration test có fixture đại diện.
- Log không chứa token, webhook URL, response URL hoặc payload nhạy cảm.

Điểm cần bảo đảm trong mọi sender Slack Web API là HTTP 200 chưa đủ để kết luận method thành công. Chỉ khi response có `ok=true` mới ghi nhận Slack chấp nhận thao tác; `ok=false` phải được phân loại theo error code và chuyển đúng trạng thái delivery. Kiểm thử riêng trường hợp HTTP 200 nhưng `ok=false`, cùng các trường hợp 429, 5xx, timeout và response sai schema, sẽ ngăn hệ thống báo thành công giả và giúp retry hoặc xử lý cấu hình đúng nguyên nhân.
