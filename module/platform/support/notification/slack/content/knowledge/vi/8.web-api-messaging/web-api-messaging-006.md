# response_metadata, warnings và thông tin chẩn đoán

Khi gọi Slack Web API, ứng dụng cần đọc toàn bộ kết quả của request để biết thao tác đã thành công hay chưa, có cảnh báo nào cần xem xét và có thông tin nào giúp điều tra sự cố. Trường `ok` cho biết kết quả ở cấp Slack API; `error` mô tả lỗi khi thao tác thất bại; `response_metadata` có thể chứa cảnh báo, thông điệp giải thích hoặc cursor phân trang tùy method. Các thông tin này phục vụ những mục đích khác nhau và không nên bị gộp thành một trạng thái thành công/thất bại duy nhất.

Trong ứng dụng Java/Spring gửi thông báo Slack, lớp tích hợp nên chuyển response thành kết quả nội bộ có cấu trúc. Kết quả đó giúp log, metric, retry và hỗ trợ vận hành đưa ra quyết định nhất quán mà không làm lộ bot token hoặc nội dung nhạy cảm.

```mermaid
flowchart TD
    A[HTTP response tu Slack] --> B[Kiem tra HTTP status]
    B --> C[Doc JSON response]
    C --> D{ok?}
    D -->|true| E[Doc channel, ts va metadata]
    D -->|false| F[Doc error va thong tin quyen]
    E --> G[Thu thap warnings/messages]
    F --> H[Phan loai loi]
    G --> I[Tao ket qua noi bo]
    H --> I
    I --> J[Log, metric va quyet dinh retry]
```

## 1. Phân biệt HTTP status và kết quả Slack API

Một request tới Slack có ít nhất hai lớp kết quả cần kiểm tra:

1. HTTP status cho biết tầng giao tiếp HTTP đã xử lý request như thế nào.
2. JSON response cho biết Slack API có thực hiện method thành công hay không.

Với nhiều method của Slack Web API, Slack có thể trả HTTP 200 nhưng JSON chứa `"ok": false`. Vì vậy, chỉ kiểm tra status 200 rồi đánh dấu thông báo đã gửi là sai. Ngược lại, HTTP 429 là tín hiệu rate limit ở tầng HTTP và cần được xử lý theo header `Retry-After`.

Ví dụ response thành công:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000100",
  "message": {
    "text": "Thanh toán PAY-1042 thất bại."
  }
}
```

Ví dụ lỗi ở cấp Slack API dù request HTTP có thể đã trả status thành công:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "incoming-webhook"
}
```

Trong ví dụ lỗi, `error` là mã để ứng dụng phân loại. `needed` và `provided` có thể xuất hiện để giải thích scope còn thiếu hoặc scope token đang có. Đây là thông tin chẩn đoán tùy response; không phải mọi lỗi đều có đủ các trường này.

Quy tắc xử lý cơ bản:

- HTTP thành công và `ok: true`: thao tác API thành công; tiếp tục lưu metadata cần thiết.
- HTTP thành công và `ok: false`: thao tác API thất bại; phân loại theo `error`.
- HTTP 429: đọc `Retry-After`, trì hoãn request theo thời gian Slack yêu cầu.
- HTTP 5xx hoặc lỗi mạng: xem là lỗi có thể tạm thời, retry có giới hạn theo chính sách.
- HTTP 4xx khác: kiểm tra status và response body; không tự động retry mọi lỗi.

## 2. Hiểu cấu trúc `response_metadata`

`response_metadata` là object bổ sung trong một số response Slack Web API. Các trường có mặt phụ thuộc method và tình huống trả về. Không nên giả định mọi method đều có object này hoặc mọi response đều có cùng một schema metadata.

Một số trường thường gặp:

| Trường | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `warnings` | Danh sách mã cảnh báo mà Slack trả về | Ghi nhận và phân loại để xem xét; thường không đồng nghĩa request thất bại |
| `messages` | Các thông điệp giải thích bổ sung | Dùng làm ngữ cảnh chẩn đoán; tránh dùng văn bản tự do làm khóa logic |
| `next_cursor` | Cursor để lấy trang tiếp theo của một số method phân trang | Truyền lại vào tham số cursor của request kế tiếp |

Ví dụ metadata có cảnh báo:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000100",
  "response_metadata": {
    "warnings": ["example_warning_code"],
    "messages": ["Một số dữ liệu tùy chọn không được xử lý."]
  }
}
```

Mã trong ví dụ là giá trị minh họa. Ứng dụng nên lưu các warning code thực tế mà Slack trả về và tham chiếu tài liệu method tương ứng để hiểu ý nghĩa. `messages` thường hướng tới con người đọc; nội dung có thể thay đổi và không nên được dùng làm điều kiện phân nhánh nghiệp vụ cứng.

Một response phân trang có thể chứa:

```json
{
  "ok": true,
  "members": ["U0123456789", "U0987654321"],
  "response_metadata": {
    "next_cursor": "dXNlcjpVMDYxTkZUVDI="
  }
}
```

`next_cursor` là chuỗi opaque do Slack cấp. Không giải mã, tự tạo hoặc xem nó như số trang. Nếu cursor có giá trị, gửi request tiếp theo với cursor đó. Khi cursor vắng mặt hoặc rỗng, quá trình phân trang đã hoàn tất theo response của method.

Một số response hoặc method cũ có thể cung cấp trường `warning` ở cấp cao nhất. Nếu SDK hoặc API version đang dùng trả trường này, hãy ghi nhận cùng nhóm cảnh báo; không mặc định chỉ đọc `response_metadata.warnings` rồi bỏ qua thông tin cảnh báo được trả ở vị trí khác.

## 3. Warnings không giống lỗi

Warning thường cho biết request đã được xử lý nhưng có điều kiện hoặc hành vi cần chú ý. Ví dụ, Slack có thể cảnh báo về header, trường dữ liệu hoặc cách gọi API chưa theo khuyến nghị. Khi `ok` là `true`, warning không tự động biến thao tác thành thất bại.

Phân biệt ba trường hợp:

| Response | Diễn giải | Hành động |
|---|---|---|
| `ok: true`, không có warning | Request thành công theo response | Lưu kết quả và tiếp tục |
| `ok: true`, có warning | Request thành công nhưng có điểm cần xem xét | Lưu kết quả; ghi warning và xử lý kỹ thuật nếu cần |
| `ok: false`, có `error` | Method thất bại | Phân loại lỗi; quyết định sửa cấu hình, sửa payload hoặc retry |

Không retry chỉ vì có warning. Retry một request đã thành công có thể tạo thông điệp Slack trùng lặp. Hãy xử lý warning bằng cách xem method, request và mã warning cụ thể; nếu cần thay đổi payload hoặc header, thực hiện thay đổi trong lần gửi sau.

Ngược lại, không được bỏ qua `ok: false` chỉ vì response có `response_metadata.messages` hoặc một thông điệp giải thích nghe có vẻ nhẹ. Trạng thái API và nội dung chẩn đoán là hai phần riêng biệt.

## 4. Dùng `response_metadata` cho phân trang

Một số method trả danh sách lớn theo nhiều trang. Slack sử dụng cursor thay cho việc ứng dụng tự tính offset. `response_metadata.next_cursor` cho biết có thể yêu cầu trang tiếp theo hay không.

Luồng phân trang điển hình:

1. Gọi method lần đầu mà không truyền cursor.
2. Xử lý các phần tử trong response hiện tại.
3. Đọc `response_metadata.next_cursor`.
4. Nếu cursor không rỗng, gọi lại cùng method với cursor đó.
5. Dừng khi cursor không còn giá trị hoặc theo giới hạn vận hành do ứng dụng đặt ra.

Ví dụ request tiếp theo với cursor:

```json
{
  "limit": 200,
  "cursor": "dXNlcjpVMDYxTkZUVDI="
}
```

Cursor chỉ có ý nghĩa đối với method và luồng phân trang mà Slack cấp nó. Không lưu cursor rồi dùng cho một method khác hoặc workspace khác. Nếu đồng bộ danh mục channel hay user, cần xử lý pagination đầy đủ; nếu chỉ gửi một thông điệp bằng `chat.postMessage`, không cần đọc cursor.

Ví dụ Java tổng quát với Slack Java SDK:

```java
String cursor = null;
do {
    final String pageCursor = cursor;
    var response = methods.usersList(request -> {
        request.limit(200);
        if (pageCursor != null && !pageCursor.isBlank()) {
            request.cursor(pageCursor);
        }
        return request;
    });

    if (!response.isOk()) {
        throw new IllegalStateException("Slack users.list failed: " + response.getError());
    }

    processUsers(response.getMembers());

    var metadata = response.getResponseMetadata();
    cursor = metadata == null ? null : metadata.getNextCursor();
} while (cursor != null && !cursor.isBlank());
```

Đây là ví dụ minh họa cho method có cursor; chữ ký getter hoặc kiểu response có thể khác theo phiên bản SDK. Cần kiểm tra method cụ thể có hỗ trợ cursor và giới hạn `limit` nào. Trong production, thêm giới hạn tổng số trang hoặc thời gian chạy, xử lý lỗi giữa chừng và lưu checkpoint nếu tác vụ đồng bộ cần tiếp tục sau khi tiến trình khởi động lại.

Không xem `next_cursor` là bằng chứng có dữ liệu mới. Nó chỉ cho biết còn trang để đọc theo snapshot/contract của method. Cũng không giả định số phần tử ở trang cuối phải bằng `limit`.

## 5. Đọc metadata bằng Slack Java SDK

Slack Java SDK ánh xạ response JSON thành các kiểu Java tương ứng với method. Với response của `chat.postMessage`, có thể kiểm tra `isOk()`, `getError()`, thông tin channel và timestamp; metadata bổ sung được truy cập nếu response có cung cấp.

Ví dụ thu thập warning và message:

```java
import java.util.List;

import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackResponseInspector {
    public SendInspection inspect(ChatPostMessageResponse response) {
        if (!response.isOk()) {
            return new SendInspection(
                false,
                response.getError(),
                null,
                null,
                List.of(),
                List.of()
            );
        }

        var metadata = response.getResponseMetadata();
        List<String> warnings = metadata == null || metadata.getWarnings() == null
            ? List.of()
            : List.copyOf(metadata.getWarnings());
        List<String> messages = metadata == null || metadata.getMessages() == null
            ? List.of()
            : List.copyOf(metadata.getMessages());

        return new SendInspection(
            true,
            null,
            response.getChannel(),
            response.getTs(),
            warnings,
            messages
        );
    }

    public record SendInspection(
        boolean success,
        String errorCode,
        String channelId,
        String messageTs,
        List<String> warnings,
        List<String> diagnosticMessages
    ) {}
}
```

Tên kiểu `ChatPostMessageResponse`, getter và kiểu dữ liệu metadata cần được đối chiếu với phiên bản Slack Java SDK trong dự án. Nếu phiên bản SDK chưa ánh xạ một trường metadata nào đó, có thể kiểm tra response JSON ở adapter HTTP phù hợp; không nên ép mọi response về một DTO giả định có đủ mọi trường.

Trong code production, kiểm tra null cho response và metadata, đồng thời giữ các danh sách bất biến khi đưa vào kết quả nội bộ. Không dùng `messages` làm mã lỗi; trường `error` mới là mã lỗi ở cấp Slack API khi có.

## 6. Tạo mô hình kết quả nội bộ có cấu trúc

Nếu mọi service tự đọc response theo cách riêng, cùng một mã lỗi có thể bị phân loại khác nhau. Nên chuẩn hóa kết quả tại adapter Slack để các lớp phía trên nhận một mô hình thống nhất.

Ví dụ:

```java
import java.util.List;

public record SlackApiResult(
    boolean httpSuccess,
    int httpStatus,
    boolean apiSuccess,
    String errorCode,
    String channelId,
    String messageTs,
    List<String> warnings,
    List<String> diagnosticMessages,
    String nextCursor,
    String requestId,
    Long retryAfterSeconds
) {}
```

Không phải method nào cũng có `channelId`, `messageTs` hoặc `nextCursor`. Những trường không áp dụng có thể để `null`; warning và message nên là danh sách rỗng nếu không có dữ liệu. `httpSuccess` và `apiSuccess` tách biệt để biểu diễn trường hợp HTTP request được xử lý nhưng Slack API trả `ok: false`.

Với một response đã được SDK phân tích, adapter có thể tạo kết quả nội bộ tương tự:

```java
public SlackApiResult toResult(ChatPostMessageResponse response) {
    var metadata = response.getResponseMetadata();
    var warnings = metadata == null || metadata.getWarnings() == null
        ? List.<String>of()
        : List.copyOf(metadata.getWarnings());
    var messages = metadata == null || metadata.getMessages() == null
        ? List.<String>of()
        : List.copyOf(metadata.getMessages());

    return new SlackApiResult(
        true,
        200,
        response.isOk(),
        response.isOk() ? null : response.getError(),
        response.getChannel(),
        response.getTs(),
        warnings,
        messages,
        null,
        null,
        null
    );
}
```

Ví dụ này giả định adapter đã nhận response HTTP 200 và SDK đã deserialize body. Nếu cần lưu HTTP status, request ID hoặc `Retry-After`, adapter HTTP phải cung cấp thêm các giá trị đó; không suy đoán chúng từ object response JSON.

## 7. Phân loại lỗi và chọn hành động

Mã lỗi Slack thường cho biết lỗi cấu hình, quyền, dữ liệu hoặc giới hạn tốc độ. Không nên retry tất cả lỗi theo cùng một chính sách.

| Nhóm | Ví dụ | Hành động phù hợp |
|---|---|---|
| Xác thực | `invalid_auth`, `token_revoked` | Kiểm tra secret, cài đặt app và trạng thái token; dừng retry liên tục |
| Scope | `missing_scope` | So sánh scope cần và scope có; cập nhật cấu hình OAuth và cài lại app khi cần |
| Channel/quyền | `channel_not_found`, `not_in_channel` | Kiểm tra workspace, channel ID và membership bot |
| Payload | `invalid_arguments`, `msg_too_long` | Kiểm tra field, kiểu dữ liệu và giới hạn nội dung; sửa payload trước khi gửi lại |
| Rate limit | HTTP 429 hoặc mã rate limit | Tôn trọng `Retry-After` và điều phối tốc độ gửi |
| Lỗi tạm thời | HTTP 5xx, timeout hoặc lỗi kết nối | Retry có giới hạn với exponential backoff và jitter |

Các mã lỗi cụ thể phụ thuộc method và response. Hãy dùng mã `error` thực tế làm dữ liệu phân loại, đồng thời tham chiếu tài liệu của method để xác nhận ý nghĩa. Không giả định mọi method đều trả cùng một danh sách lỗi.

Nếu Slack trả `ok: false` với `missing_scope`, tăng số lần retry không làm token có thêm quyền. Nếu `not_in_channel`, cần thêm bot vào channel hoặc sửa mapping. Những lỗi này nên chuyển thành trạng thái cần can thiệp thay vì tạo vòng lặp retry.

## 8. Dùng warnings và messages trong chẩn đoán

Warning code và diagnostic message có ích khi tìm nguyên nhân request không theo khuyến nghị hoặc một phần dữ liệu không được xử lý như mong đợi. Tuy nhiên, không nên ghi toàn bộ response hoặc nội dung request vào log để có được ngữ cảnh.

Một bản ghi log có cấu trúc có thể chứa:

- `eventId` nội bộ để liên kết sự kiện nghiệp vụ.
- Tên method, ví dụ `chat.postMessage`.
- `workspaceKey` và recipient key nội bộ.
- Channel ID nếu chính sách log cho phép.
- HTTP status và `ok`.
- `error` và các warning code.
- `response_metadata.messages` đã được giới hạn độ dài.
- Request ID do Slack cung cấp nếu có.
- Số lần thử và thời gian xử lý.

Không log bot token, header `Authorization`, webhook URL, toàn bộ secret hoặc payload có dữ liệu nhạy cảm. Nếu diagnostic message có thể chứa nội dung do người dùng cung cấp, hãy giới hạn độ dài và áp dụng chính sách lọc trước khi ghi log. Không dùng message tự do làm metric label vì nội dung thay đổi có thể tạo cardinality rất cao.

Ví dụ log có cấu trúc ở dạng JSON:

```json
{
  "eventId": "evt-2026-00142",
  "method": "chat.postMessage",
  "workspaceKey": "production",
  "recipientKey": "support-on-call",
  "httpStatus": 200,
  "apiSuccess": false,
  "errorCode": "missing_scope",
  "warnings": [],
  "requestId": "req-example-123",
  "attempt": 1
}
```

Các giá trị là minh họa. Nếu Slack response có header `x-slack-req-id`, lưu giá trị này để đối chiếu khi cần hỗ trợ. Với rate limit, ghi nhận `Retry-After` đã nhận và thời điểm lần thử tiếp theo được lên lịch. Không ghi raw response header chứa thông tin xác thực.

## 9. Xử lý HTTP 429 và header Retry-After

Rate limit thường được thể hiện bằng HTTP 429. Slack gửi header `Retry-After` cho biết số giây cần chờ trước khi thử lại. Đây là thông tin ở tầng HTTP response header, không phải một trường thay thế cho `response_metadata`.

Quy trình xử lý:

1. Đọc HTTP status và giá trị `Retry-After`.
2. Chuyển giá trị thành thời điểm gửi tiếp theo.
3. Đưa công việc vào hàng đợi hoặc bộ lập lịch thay vì giữ thread chờ lâu.
4. Giới hạn số lần retry và tổng thời gian chờ.
5. Phối hợp tốc độ giữa các worker gọi cùng method/workspace để tránh tiếp tục vượt giới hạn.

Nếu không có header `Retry-After`, dùng chính sách dự phòng thận trọng của ứng dụng và backoff có jitter. Không đọc `response_metadata.warnings` để suy ra thời gian chờ. Warning không thay thế rate-limit header.

Với lỗi timeout sau khi gửi `chat.postMessage`, Slack có thể đã tạo message nhưng client không nhận được response. Trạng thái khi đó là chưa xác định. Dùng event ID để deduplicate phía ứng dụng và có quy trình đối soát trước khi retry để hạn chế gửi trùng.

## 10. Quan sát và cảnh báo từ dữ liệu chẩn đoán

Nên theo dõi các metric có giá trị vận hành, ví dụ:

- Số request thành công và thất bại theo method.
- Số response `ok: false` theo nhóm error code.
- Số warning theo warning code.
- Số HTTP 429 và thời gian chờ retry.
- Số lỗi 5xx, timeout và độ trễ gửi.
- Số thông báo ở trạng thái chưa xác định hoặc dead-letter.
- Số trang đã đọc và số lần phân trang thất bại đối với tác vụ đồng bộ.

Giữ metric label ở mức có kiểm soát như method, môi trường và nhóm lỗi. Không dùng event ID, request ID, channel ID hay diagnostic message làm label cho mọi metric vì số lượng giá trị có thể tăng không giới hạn. Những giá trị chi tiết phù hợp hơn với log hoặc trace.

Khi warning tăng đột ngột, hãy kiểm tra thay đổi gần đây ở formatter, SDK, header HTTP và method được gọi. Một warning không nhất thiết làm gián đoạn gửi, nhưng số lượng tăng có thể báo hiệu một thay đổi tích hợp sắp gây lỗi hoặc đang dùng API chưa đúng cách.

## 11. Kiểm thử response_metadata và warnings

Không cần gọi Slack thật để kiểm thử logic phân tích response. Có thể tạo response mẫu hoặc mock Slack Java SDK để bao phủ các trường hợp thành công, warning, lỗi và phân trang.

Các trường hợp cần có:

| Kịch bản | Kết quả mong đợi |
|---|---|
| `ok: true`, không metadata | Đánh dấu thành công, danh sách warning/message rỗng |
| `ok: true`, có `warnings` | Thành công kèm warning; không retry chỉ vì warning |
| `ok: true`, có `messages` | Lưu diagnostic message đã giới hạn độ dài |
| `ok: false`, có `error` | Đánh dấu thất bại và phân loại theo error code |
| Không có `response_metadata` | Parser không ném lỗi null pointer |
| Metadata không có `next_cursor` | Kết thúc phân trang |
| Có `next_cursor` | Gửi request tiếp theo với đúng cursor |
| HTTP 429 có `Retry-After` | Lên lịch retry theo thời gian được yêu cầu |
| HTTP 200 nhưng `ok: false` | Không đánh dấu gửi thành công |
| Warning kèm `ok: true` | Không tạo bản gửi thứ hai |

Với unit test, có thể mock `ChatPostMessageResponse` để xác nhận adapter đọc `isOk()`, `getError()` và metadata. Với test adapter HTTP, dùng response giả để xác nhận status, body, `Retry-After` và `x-slack-req-id` được chuyển vào mô hình kết quả. Không ghi token hoặc webhook URL vào fixture.

Với tác vụ phân trang, kiểm tra cursor rỗng, cursor null, nhiều trang và lỗi ở giữa quá trình. Xác nhận tác vụ không lặp vô hạn nếu Slack trả lại cursor giống nhau do dữ liệu hoặc lỗi xử lý; có thể theo dõi cursor đã thấy hoặc giới hạn số trang để bảo vệ worker.

## 12. Ví dụ hoàn chỉnh: chẩn đoán một lần gửi cảnh báo

Giả sử ứng dụng nhận `PaymentFailed` và gọi `chat.postMessage` tới channel của nhóm trực. Adapter Slack nhận HTTP response, xác nhận status, sau đó kiểm tra `ok`. Nếu `ok: true`, adapter lấy `channel` và `ts`, đọc `response_metadata.warnings` và `messages` nếu có, rồi tạo `SlackApiResult` với `apiSuccess = true`. Service lưu timestamp để dùng khi cần reply trong thread. Warning được ghi nhận để nhóm phát triển xem xét, nhưng không tạo một lần gửi lại.

Nếu Slack trả HTTP 200 với `ok: false` và `error = missing_scope`, adapter trả kết quả thất bại kèm mã lỗi. Worker chuyển thông báo sang trạng thái cần sửa cấu hình, ghi `eventId`, method, recipient key và mã lỗi, rồi dừng retry. Quản trị viên cập nhật scope `chat:write` và cài lại app theo quy trình. Sau khi xác nhận token mới, worker có thể phát lại sự kiện theo chính sách.

Nếu request bị rate limit, adapter đọc HTTP 429 và `Retry-After`, đưa công việc về hàng đợi với thời điểm gửi tiếp theo. Nếu là timeout, worker đánh dấu kết quả chưa xác định và kiểm tra khả năng message đã được tạo trước khi gửi lại. Khi cần hỗ trợ từ Slack, nhóm vận hành có thể cung cấp request ID từ header `x-slack-req-id` cùng method, thời điểm và error code, sau khi loại bỏ mọi secret.

Khi response được chuẩn hóa, mỗi lớp trong ứng dụng biết mình phải làm gì: sender cung cấp kết quả, notification service cập nhật trạng thái, worker quyết định retry, còn hệ thống quan sát ghi lại warning và chẩn đoán. Cách xử lý tách biệt này giúp ứng dụng Java/Spring phát hiện lỗi sớm, điều tra có căn cứ và tránh gửi trùng hoặc bỏ sót cảnh báo.
