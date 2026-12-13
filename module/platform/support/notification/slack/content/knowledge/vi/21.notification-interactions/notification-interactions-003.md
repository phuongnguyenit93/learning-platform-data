# Payload `block_actions` và thông tin người dùng, workspace, thông điệp

## `block_actions` mô tả một thao tác trên Block Kit

Khi người dùng nhấn button, chọn option hoặc thay đổi một interactive element trong Block Kit, Slack gửi interaction payload tới Request URL đã cấu hình trong phần **Interactivity & Shortcuts** của Slack app. Với action phát sinh từ message, payload thường có `type: "block_actions"`.

Payload cho biết ai thực hiện thao tác, app/workspace nào nhận thao tác, action nào được kích hoạt và message hoặc view nào chứa thành phần đó. Backend Java/Spring cần đọc các thông tin này để định tuyến tới handler phù hợp, xác định đúng đối tượng nghiệp vụ và phản hồi Slack.

Không nên xem payload là một object đơn giản chỉ có `user` và `value`. Một interaction có thể chứa nhiều lớp context:

- **App và workspace:** `api_app_id`, `team`, `enterprise`, `is_enterprise_install`.
- **Người thực hiện:** `user`.
- **Vị trí thao tác:** `container`, `channel`, `message` hoặc `view` tùy surface.
- **Action được kích hoạt:** mảng `actions` với `action_id`, `block_id`, `type`, `value` và dữ liệu lựa chọn tương ứng.
- **State của form:** `state.values` khi interaction có input state.
- **Khả năng phản hồi:** `trigger_id` và/hoặc `response_url` khi loại interaction cung cấp.

```mermaid
flowchart TD
    A[Người dùng tương tác với Block Kit] --> B[Slack gửi block_actions]
    B --> C[Spring endpoint nhận raw form body]
    C --> D[Xác minh chữ ký Slack]
    D --> E[Parse JSON trong trường payload]
    E --> F[Kiểm tra app, workspace và user]
    F --> G[Đọc action_id, value và state]
    G --> H[Đọc message hoặc view context]
    H --> I[Lưu command và acknowledgment]
    I --> J[Business handler kiểm tra quyền và trạng thái]
```

Với module thông báo Slack cho Java/Spring, `block_actions` là đầu vào để xử lý thao tác người dùng từ message hoặc view. Nó không phải bằng chứng rằng nghiệp vụ đã hoàn tất; backend vẫn phải xác minh danh tính, quyền và trạng thái đối tượng trong hệ thống nguồn.

## Hình dạng tổng quát của payload

Slack gửi Interactivity request dưới dạng `application/x-www-form-urlencoded`. Trường `payload` chứa JSON được URL-encode. Backend cần giữ nguyên raw body để xác minh `X-Slack-Signature`, sau đó mới giải mã trường `payload` và parse JSON.

Một payload message button được rút gọn có thể trông như sau:

```json
{
  "type": "block_actions",
  "api_app_id": "A0123456789",
  "team": {
    "id": "T0123456789",
    "domain": "support-workspace"
  },
  "enterprise": null,
  "is_enterprise_install": false,
  "user": {
    "id": "U0123456789",
    "username": "an.nguyen",
    "team_id": "T0123456789"
  },
  "channel": {
    "id": "C0123456789",
    "name": "support-oncall"
  },
  "container": {
    "type": "message",
    "message_ts": "1734000000.000100",
    "channel_id": "C0123456789",
    "is_ephemeral": false
  },
  "message": {
    "type": "message",
    "user": "U_BOT12345",
    "ts": "1734000000.000100",
    "text": "Ticket SUP-4821 cần được xử lý",
    "thread_ts": "1733999000.000050"
  },
  "actions": [
    {
      "action_id": "ticket_acknowledge",
      "block_id": "ticket_actions_v1",
      "type": "button",
      "action_ts": "1734000123.000200",
      "value": "SUP-4821"
    }
  ],
  "trigger_id": "1234567890.1234567890.abcdef",
  "response_url": "https://hooks.slack.com/actions/example"
}
```

Đây là ví dụ minh họa đã rút gọn và thay các giá trị nhạy cảm. Payload thực tế có thể có thêm field, thiếu field hoặc dùng cấu trúc khác tùy element và surface. Không coi mọi field trong ví dụ là bắt buộc. Ví dụ cũng không thể hiện toàn bộ cấu trúc của modal input hoặc các loại select.

### Request body khác với JSON payload bên trong

Một request Interactivity điển hình có body dạng form:

```text
payload=%7B%22type%22%3A%22block_actions%22%2C...%7D
```

Nếu controller dùng `@RequestBody String` rồi parse trực tiếp thành JSON, việc parse sẽ thất bại vì body bên ngoài là form-urlencoded. Trình tự đúng là:

1. Đọc raw body nguyên vẹn.
2. Xác minh chữ ký trên raw body và timestamp header.
3. Parse form-urlencoded để lấy giá trị `payload`.
4. URL-decode giá trị `payload` đúng một lần.
5. Parse JSON thành DTO hoặc `JsonNode`.

Không decode toàn bộ body trước khi xác minh chữ ký. Chữ ký Slack được tính trên raw body nhận được, không phải chuỗi đã decode hoặc JSON đã serialize lại.

## Thông tin app, workspace và enterprise

### `api_app_id`: app nào nhận interaction

`api_app_id` xác định Slack app mà interaction payload hướng tới. Backend nên so sánh giá trị này với app ID đã cấu hình cho Request URL sau khi chữ ký request được xác minh.

Nếu một endpoint phục vụ nhiều Slack app, phải xác định Signing Secret từ route hoặc registry tin cậy trước khi xác minh. Sau đó mới kiểm tra `api_app_id` trong payload đã được xác minh. Không dùng `api_app_id` chưa xác minh để tự chọn secret rồi tin payload ngay.

App ID không phải bot token và cũng không phải workspace ID. Không dùng nó thay cho `team.id` khi tra installation.

### `team`: workspace gửi interaction

Object `team` thường có `id` và có thể có `domain` hoặc metadata khác. `team.id` là workspace ID cần dùng trong logic multi-workspace; `domain` là tên miền/slug hiển thị, có thể thay đổi và không nên dùng làm khóa.

Trong một số ngữ cảnh enterprise installation, `team` có thể không có hoặc không đại diện cho một workspace cụ thể. Vì vậy, không được mặc định `team.id` luôn tồn tại. Hãy xử lý null/thiếu field theo loại installation và event context.

### `enterprise` và `is_enterprise_install`

`enterprise` có thể chứa `id` và `name` của Enterprise Grid. `is_enterprise_install` cho biết app được cài đặt ở cấp enterprise trong ngữ cảnh payload đó.

Phải phân biệt hai điều:

- Workspace có thể là thành viên của một Enterprise Grid.
- App có thể được cài ở cấp workspace hoặc cấp enterprise.

Việc `team` thuộc một enterprise không tự chứng minh app được cài ở cấp enterprise. Resolver cần dùng `is_enterprise_install` và installation record đã lưu từ OAuth, đồng thời tuân theo policy của API method.

Một context routing nội bộ có thể gồm:

```java
public record SlackInteractionContext(
    String appId,
    String teamId,
    String enterpriseId,
    boolean enterpriseInstall
) {}
```

Đây là context để tra installation và kiểm tra tenant. Không tự tạo `teamId` từ tên channel hoặc suy ra `enterpriseInstall` chỉ vì `enterpriseId` có giá trị.

## Thông tin người dùng: `user`

Object `user` mô tả người đã thực hiện interaction. Các field thường gặp gồm:

| Field | Ý nghĩa | Cách dùng |
|---|---|---|
| `user.id` | Slack user ID của người nhấn | Định danh chính để ánh xạ tới tài khoản nội bộ |
| `user.username` | Username/handle được payload cung cấp trong một số dạng payload | Metadata hiển thị; có thể đổi và không nên dùng làm khóa |
| `user.name` | Tên hiển thị nếu có | Chỉ dùng để trình bày; không phải bằng chứng danh tính ổn định |
| `user.team_id` | Workspace context của user nếu được cung cấp | Dùng để kiểm tra context, không thay thế `team.id` của payload |

Không phải mọi payload đều có đủ các field này. Nên yêu cầu `user.id` cho các thao tác cần biết actor; xử lý rõ trường hợp thiếu hoặc không ánh xạ được user.

### Người nhấn button không phải người tạo message

Đây là một phân biệt quan trọng:

- `user.id` ở cấp payload là người đang nhấn button hoặc tương tác với element.
- `message.user` là user ID của người gửi message, nếu message được gửi bởi user.
- `message.bot_id` hoặc metadata app có thể cho biết message được gửi bởi bot/app.

Trong cảnh báo do bot gửi, `message.user` có thể không phải người nhấn. Không dùng `message.user` để gán người nhận ticket. Actor thực hiện hành động phải lấy từ `user.id` ở cấp payload và ánh xạ sang tài khoản nghiệp vụ.

### Ánh xạ Slack user sang danh tính nội bộ

Slack user ID chỉ cho biết actor trong Slack context. Hệ thống hỗ trợ vẫn cần ánh xạ tới user nội bộ, kiểm tra tenant và quyền. Ví dụ, một user có thể đọc channel nhưng không được phép nhận ticket thuộc nhóm khác.

Quy trình gợi ý:

1. Lấy `user.id` và workspace/enterprise context đã xác minh.
2. Tra mapping Slack user ID tới account nội bộ đã được liên kết qua quy trình xác thực.
3. Kiểm tra account còn hoạt động và thuộc tenant phù hợp.
4. Kiểm tra role/permission trên đối tượng cụ thể.
5. Ghi actor nội bộ vào audit khi state transition thành công.

Không tin `username`, tên hiển thị hoặc `value` trong button làm căn cứ phân quyền. Không cho phép người dùng tự gán Slack ID của người khác qua dữ liệu client.

## Thông tin message và vị trí tương tác

### `channel`

Object `channel` thường có `id` và `name`. `channel.id` là định danh conversation; `name` chỉ là metadata hiển thị. Trong một số context, object `channel` có thể không xuất hiện hoặc không đủ thông tin.

Nếu interaction phát sinh từ message, `container.channel_id` cũng có thể cung cấp channel ID. Hãy xác định field nào được đảm bảo bởi loại payload đang xử lý và kiểm tra tính nhất quán khi cả hai cùng xuất hiện. Không định tuyến bằng `channel.name`.

### `container`

`container` mô tả nơi chứa interactive element. Với message action, thường có:

- `container.type`: loại container, thường là `message`.
- `container.channel_id`: channel chứa message.
- `container.message_ts`: timestamp của message chứa action.
- `container.is_ephemeral`: cho biết message có phải ephemeral hay không nếu field được cung cấp.

Các interaction từ modal hoặc surface khác có thể có container/context khác. Không giả định mọi `block_actions` đều có `container.type = message`.

### `message`

Với action phát sinh từ message, payload có thể chứa object `message`. Một số field cần quan tâm:

| Field | Ý nghĩa |
|---|---|
| `message.ts` | Timestamp của message chứa action |
| `message.thread_ts` | Timestamp message gốc nếu message nằm trong thread |
| `message.user` | User gửi message, nếu có |
| `message.bot_id` | Bot identity của message nếu được cung cấp |
| `message.text` | Nội dung text của message |
| `message.blocks` | Block Kit structure đã được đăng |
| `message.subtype` | Subtype nếu message thuộc một loại đặc biệt |

`message.ts` xác định message hiện tại; `message.thread_ts` xác định root của thread. Không nhầm `message.thread_ts` với timestamp của action hoặc `container.message_ts`.

Với message do bot tạo, `message.user` có thể vắng mặt hoặc mang bot user identity tùy payload. Dùng `user.id` ở cấp payload để xác định người nhấn; dùng `container`/`message` để xác định nơi button xuất hiện.

### `view` trong tương tác từ modal

Nếu Block Kit element nằm trong modal, payload có thể có object `view` thay cho context message. Những field hữu ích gồm:

- `view.id`: ID của view.
- `view.callback_id`: ID do ứng dụng định nghĩa khi mở view.
- `view.private_metadata`: chuỗi metadata do ứng dụng gắn vào view.
- `view.state.values`: dữ liệu input hiện tại trong view.
- `view.hash`: giá trị dùng cho cơ chế kiểm soát cập nhật view theo phiên bản.

`private_metadata` là dữ liệu do ứng dụng cung cấp và được gửi lại trong interaction; không dùng nó làm nơi lưu secret hoặc bỏ qua kiểm tra quyền. `view.hash` hỗ trợ bảo vệ thao tác update view khỏi ghi đè state mới hơn, nhưng không phải idempotency key nghiệp vụ.

## Mảng `actions`: người dùng đã tương tác với element nào?

`actions` là mảng mô tả một hoặc nhiều action phát sinh. Với button, select hoặc interactive element, mỗi phần tử có thể chứa các field sau:

| Field | Ý nghĩa | Ghi chú |
|---|---|---|
| `action_id` | ID do ứng dụng đặt cho element | Dùng định tuyến tới handler; nên ổn định và có ý nghĩa |
| `block_id` | ID của block chứa element | Giúp xác định block instance trong message/view |
| `type` | Loại element như `button`, `static_select`, `users_select` | Quyết định field dữ liệu cần đọc |
| `action_ts` | Timestamp khi action xảy ra | Có ích cho audit và phân biệt thao tác |
| `value` | Giá trị app gắn vào element, nếu loại element hỗ trợ | Dùng làm tham chiếu; phải kiểm tra với database |
| `text` | Nhãn hiển thị của element nếu payload cung cấp | Không dùng làm khóa hoặc phân quyền |
| `selected_option` | Option được chọn ở một số select | Cấu trúc có `value` và text option |
| `selected_options` | Danh sách option được chọn ở multi-select | Có thể rỗng hoặc nhiều phần tử |
| `selected_user` / `selected_users` | User được chọn trong user select | Đây là đối tượng được chọn, khác người đang tương tác |
| `selected_channel` / `selected_conversation` | Channel/conversation được chọn | Cần kiểm tra workspace và quyền |
| `selected_date` / `selected_time` | Giá trị ngày/giờ được chọn | Cần parse theo format và timezone đã định nghĩa |

Không phải mọi action đều có tất cả field trên. Đọc field theo `type` của element và xử lý null/thiếu field. Slack có thể bổ sung loại element hoặc field theo phiên bản Block Kit; parser nên chịu được field không nhận diện.

### `action_id` khác `block_id` và `value`

- `action_id` xác định loại hành động mà backend cần xử lý, ví dụ `ticket_acknowledge`.
- `block_id` xác định block chứa element, ví dụ `ticket_actions_v1`.
- `value` mang dữ liệu ứng dụng gắn vào element, ví dụ ticket ID `SUP-4821`.

Ví dụ button:

```json
{
  "type": "button",
  "action_id": "ticket_acknowledge",
  "block_id": "ticket_actions_v1",
  "text": {
    "type": "plain_text",
    "text": "Nhận xử lý"
  },
  "value": "SUP-4821"
}
```

Backend nên dùng `action_id` để chọn handler, sau đó kiểm tra `value` có phải ID ticket hợp lệ và có khớp với message context/record đã lưu hay không. Không dùng text “Nhận xử lý” để quyết định hành động vì nhãn có thể thay đổi hoặc được bản địa hóa.

### Các loại action cần xử lý theo schema riêng

Ví dụ với select element, payload có thể chứa `selected_option`:

```json
{
  "action_id": "ticket_priority",
  "block_id": "ticket_fields",
  "type": "static_select",
  "selected_option": {
    "text": {
      "type": "plain_text",
      "text": "P1 - High"
    },
    "value": "P1"
  }
}
```

Với multi-select, đọc `selected_options` và kiểm tra từng value theo danh sách lựa chọn được phép. Với user select, `selected_user` là người được chọn trong control, không phải người nhấn; actor vẫn là `user.id` ở cấp payload.

Với datepicker/time picker, đọc field ngày/giờ đúng loại và chuyển thành kiểu thời gian có timezone theo quy tắc nghiệp vụ. Không dùng timezone mặc định của JVM để diễn giải giá trị ngày/giờ.

## `state.values`: dữ liệu input trong Block Kit

Khi message hoặc modal có input elements, payload có thể chứa `state.values`. Đây là cấu trúc lồng theo `block_id` rồi tới `action_id`; mỗi input có object với `type` và field giá trị phù hợp.

Ví dụ rút gọn:

```json
{
  "state": {
    "values": {
      "ticket_details_block": {
        "resolution_note": {
          "type": "plain_text_input",
          "value": "Đã liên hệ người dùng và xác nhận khắc phục."
        },
        "resolution_type": {
          "type": "static_select",
          "selected_option": {
            "text": {
              "type": "plain_text",
              "text": "Resolved"
            },
            "value": "resolved"
          }
        }
      }
    }
  }
}
```

Không giả định `state.values` luôn tồn tại hoặc có đủ mọi input. Một button click đơn giản có thể không gửi state. Với input trong modal, đọc `view.state.values` theo payload tương ứng. Kiểm tra cả `block_id`, `action_id`, `type` và giá trị trước khi đưa vào business command.

### Không phụ thuộc thứ tự của JSON object

`state.values` là map lồng nhau; không nên lấy phần tử đầu tiên rồi giả định đó là input cần xử lý. Hãy tra đúng key `block_id` và `action_id` đã định nghĩa trong Block Kit builder. Nếu thiếu key bắt buộc, trả lỗi validation phù hợp và không thực hiện thay đổi nghiệp vụ.

## `trigger_id` và `response_url` là khả năng phản hồi tạm thời

### `trigger_id`

`trigger_id` là giá trị ngắn hạn Slack cấp cho một interaction, thường dùng để mở modal hoặc thực hiện một thao tác tương tác cần trigger. Trigger ID có thời hạn rất ngắn, khoảng **3 giây**, và chỉ sử dụng được một lần.

Nếu cần gọi `views.open`, hãy thực hiện nhanh sau khi nhận interaction và không đưa trigger ID vào hàng đợi dài hạn. Không lưu trigger ID để dùng sau vài phút hoặc dùng lại cho nhiều request. Nếu xử lý nghiệp vụ dài, lưu command riêng; không dựa vào trigger ID để tiếp tục workflow sau đó.

### `response_url`

`response_url` là URL capability do Slack cung cấp trong một số interaction để ứng dụng gửi response liên quan tới message. Tùy loại payload và surface, field này có thể không tồn tại. Nó không phải Incoming Webhook URL cố định và cũng không phải URL trang nghiệp vụ.

Hãy xem `response_url` như secret tạm thời:

- Không ghi đầy đủ vào log, trace, metric hoặc error report.
- Không gửi cho client hoặc người dùng khác.
- Không lưu lâu dài trong database nếu không có yêu cầu rõ ràng; nếu cần dùng nền, bảo vệ như credential và tuân thủ thời hạn của Slack.
- Chỉ dùng cho phản hồi thuộc interaction và theo khả năng Slack cho phép.
- Không giả định mọi interaction đều có `response_url`.

Khi không có `response_url`, ứng dụng có thể dùng Web API phù hợp để cập nhật message nếu đã có `channel`/`ts` và token có quyền.

## Xác minh request và parse payload trong Spring

Slack Interactivity gửi form-urlencoded body với trường `payload`. Trước khi parse JSON, backend phải xác minh `X-Slack-Signature` và `X-Slack-Request-Timestamp` trên raw body bằng Signing Secret của app. Không dùng legacy `token` field trong payload để xác thực request.

Luồng xử lý:

1. Đọc raw body dạng byte và các signature headers.
2. Xác minh HMAC-SHA256, timestamp chống replay và chữ ký constant-time.
3. Giải mã form-urlencoded để lấy `payload`.
4. Parse JSON vào `JsonNode` hoặc DTO có field tùy chọn.
5. Kiểm tra `type == "block_actions"`.
6. Kiểm tra `api_app_id`, `team.id`/`enterprise.id` và `is_enterprise_install` theo installation đã cấu hình.
7. Lấy `user.id`, `actions`, message/container hoặc view context.
8. Lưu command bền vững trước khi acknowledgment nếu cần xử lý bất đồng bộ.

### Ví dụ parse form-urlencoded sau xác minh

```java
public String extractPayloadJson(byte[] rawBody) {
    String form = new String(rawBody, StandardCharsets.UTF_8);

    for (String pair : form.split("&")) {
        int separator = pair.indexOf('=');
        String rawKey = separator >= 0 ? pair.substring(0, separator) : pair;
        String rawValue = separator >= 0 ? pair.substring(separator + 1) : "";

        String key = URLDecoder.decode(rawKey, StandardCharsets.UTF_8);
        if ("payload".equals(key)) {
            return URLDecoder.decode(rawValue, StandardCharsets.UTF_8);
        }
    }

    throw new IllegalArgumentException("Missing Slack payload form field");
}
```

Hàm trên là ví dụ cho body form đơn giản. Trong ứng dụng thực tế, dùng parser form-urlencoded của framework hoặc một thư viện đã được kiểm tra để xử lý encoding, dấu `+`, ký tự Unicode và trường lặp một cách nhất quán. Không parse form bằng cách tách chuỗi nếu endpoint cần hỗ trợ đầy đủ các trường hợp encoding phức tạp.

### Dùng `JsonNode` cho payload có nhiều biến thể

Một DTO cứng với mọi field bắt buộc có thể thất bại khi Slack gửi payload từ một loại element khác. Có thể parse bằng `JsonNode` trước, kiểm tra field theo `type`, sau đó chuyển sang DTO nội bộ đã chuẩn hóa.

Ví dụ:

```java
JsonNode root = objectMapper.readTree(payloadJson);

if (!"block_actions".equals(root.path("type").asText())) {
    throw new UnsupportedInteractionException();
}

String appId = root.path("api_app_id").asText(null);
String userId = root.path("user").path("id").asText(null);
String teamId = root.path("team").path("id").asText(null);
String enterpriseId = root.path("enterprise").path("id").asText(null);
boolean enterpriseInstall = root.path("is_enterprise_install").asBoolean(false);

JsonNode actions = root.path("actions");
if (!actions.isArray() || actions.isEmpty()) {
    throw new IllegalArgumentException("block_actions has no actions");
}

JsonNode firstAction = actions.get(0);
String actionId = firstAction.path("action_id").asText(null);
String actionValue = firstAction.path("value").asText(null);
String actionTs = firstAction.path("action_ts").asText(null);
```

Ví dụ này đọc action đầu tiên để minh họa. Nếu payload có nhiều action, ứng dụng phải duyệt và xử lý theo hợp đồng element thay vì luôn giả định chỉ có một phần tử. Kiểm tra field bắt buộc theo handler cụ thể; không dùng `asText()` để biến field thiếu thành chuỗi rỗng rồi tiếp tục như dữ liệu hợp lệ.

## Chuẩn hóa payload thành command nội bộ

Không nên để toàn bộ domain service phụ thuộc trực tiếp vào cấu trúc JSON của Slack. Sau khi xác minh và parse, tạo command nội bộ chỉ chứa dữ liệu cần thiết:

```java
public record SlackBlockActionCommand(
    String appId,
    String workspaceId,
    String enterpriseId,
    boolean enterpriseInstall,
    String actorSlackUserId,
    String actionId,
    String actionValue,
    String blockId,
    String actionTimestamp,
    String channelId,
    String messageTs,
    String threadTs,
    String viewId
) {}
```

Các field có thể null tùy loại surface. Command factory phải xác định nguồn dữ liệu ưu tiên và kiểm tra nhất quán:

- Workspace context lấy từ `team.id` khi có; enterprise context lấy từ `enterprise.id`.
- Actor lấy từ `user.id`, không lấy từ `message.user`.
- Action routing lấy từ `action_id`.
- Business reference lấy từ `value` hoặc state field theo loại element, rồi kiểm tra với database.
- Message context lấy từ `container` và `message`; view context lấy từ `view`.
- Không copy `trigger_id` hoặc `response_url` vào command bền vững nếu worker không cần dùng capability tạm thời.

Lưu raw payload đầy đủ chỉ khi có nhu cầu audit rõ ràng và chính sách retention/PII cho phép. Thông thường nên lưu correlation ID, field đã chuẩn hóa và một phần metadata đã làm sạch.

## Liên kết action với đúng message và thread

Với action trên message, `container.channel_id` và `container.message_ts` giúp xác định message chứa button. `message.thread_ts` cho biết message nằm trong thread nào nếu có.

Khi cập nhật message bằng `chat.update`, cần `channel` và `ts` của chính message cần cập nhật. Không truyền `thread_ts` thay cho `ts` nếu muốn sửa reply. Khi gửi phản hồi vào thread, dùng `thread_ts` của root theo chính sách thread.

Một message có thể được đăng bởi bot nhưng được nhiều user tương tác. Do đó, message ID xác định nơi tương tác xuất hiện; `user.id` xác định actor; `action_id` xác định loại thao tác. Ba thông tin này phục vụ ba mục đích khác nhau và không được trộn lẫn.

Nếu message là ephemeral, `container.is_ephemeral` có thể cho biết điều đó. Cần xem xét giới hạn của thao tác update/response với ephemeral message và API method tương ứng. Không giả định mọi message context đều có thể được cập nhật bằng cùng một phương thức.

## Bảo mật và tin cậy dữ liệu trong payload

Payload có chữ ký hợp lệ chứng minh request được ký bởi Slack và không bị thay đổi sau khi ký. Điều đó không có nghĩa mọi giá trị trong payload đều là dữ liệu nghiệp vụ có thẩm quyền hoặc người nhấn được phép thực hiện hành động.

Các nguyên tắc:

- Xác minh chữ ký trên raw body trước khi parse.
- Kiểm tra timestamp để hạn chế replay và chống xử lý trùng bằng idempotency riêng.
- Kiểm tra `api_app_id` khớp Slack app dự kiến.
- Kiểm tra workspace/enterprise context khớp installation và destination.
- Ánh xạ `user.id` sang actor nội bộ, sau đó kiểm tra quyền trên đối tượng.
- Xem `value`, `private_metadata`, selected option và input state là dữ liệu cần validation.
- Không dùng tên channel, username hoặc text label làm định danh chính.
- Không ghi Signing Secret, bot token, `response_url`, `trigger_id` hoặc raw payload nhạy cảm vào log.
- Giới hạn kích thước request body và số action/input được chấp nhận.
- Không thực hiện state transition chỉ vì action ID hợp lệ; kiểm tra trạng thái mới nhất trong database.

`trigger_id` và `response_url` là capability có thể cho phép một thao tác hoặc phản hồi trong thời gian giới hạn. Nếu bị lộ qua log hoặc trace, người khác có thể sử dụng chúng trong phạm vi còn hiệu lực. Hãy redact trước khi log exception hoặc request metadata.

## Chống xử lý trùng và xử lý click đồng thời

Người dùng có thể nhấn button nhiều lần hoặc Slack gửi lại request nếu endpoint không acknowledgment đúng hạn. Payload `block_actions` không nên được xem như một lệnh chỉ đến đúng một lần.

Có thể xây dựng idempotency key nội bộ từ context đã xác minh, chẳng hạn:

- `api_app_id` và workspace/enterprise context.
- `user.id`.
- `action_id` và `action_ts` nếu có.
- `container.message_ts` hoặc `view.id`.
- ID đối tượng nghiệp vụ đã được kiểm tra.

Đây là gợi ý khóa, không phải một Slack request ID chuẩn áp dụng cho mọi payload. Kết hợp unique constraint với idempotency của domain. Ví dụ, chỉ một người có thể nhận ticket đang mở; dùng câu lệnh cập nhật có điều kiện để hai click đồng thời không cùng thắng.

Nếu command đã được lưu nhưng Slack không nhận được acknowledgment, request có thể được gửi lại. Backend nhận ra command đã tồn tại, không thực hiện side effect nghiệp vụ lần nữa và trả acknowledgment phù hợp.

## Kiểm thử `block_actions` payload

Kiểm thử cần bao phủ nhiều loại surface và element, không chỉ button đơn giản.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Button click từ message | Đọc đúng `action_id`, `value`, `user.id`, channel và message context |
| Message do bot gửi, user khác nhấn | Actor là `payload.user.id`, không phải `message.user` |
| Channel object thiếu nhưng container có channel ID | Dùng context hợp lệ theo schema và kiểm tra nhất quán |
| Enterprise installation không có team object | Xử lý `team.id` null và dùng enterprise context theo installation |
| `api_app_id` không khớp app cấu hình | Từ chối sau khi xác minh chữ ký |
| Static select | Đọc `selected_option.value` |
| Multi-select | Đọc và validate từng `selected_options` |
| User select | Phân biệt `selected_user` với actor `user.id` |
| Input block trong modal | Đọc đúng `view.state.values[block_id][action_id]` |
| Action không có `value` | Handler không giả định value luôn tồn tại |
| Payload có nhiều action | Duyệt theo schema; không chỉ xử lý phần tử đầu nếu nghiệp vụ cần nhiều |
| `message.thread_ts` tồn tại | Giữ đúng root thread và message timestamp riêng biệt |
| Ephemeral message | Xử lý theo loại container và giới hạn API tương ứng |
| `trigger_id` hết hạn | Không dùng lại; báo lỗi mở modal phù hợp |
| `response_url` không có | Dùng phương thức phản hồi khác nếu có quyền và context |
| Raw body bị thay đổi sau khi ký | Signature verification thất bại |
| Click lặp hoặc retry request | Idempotency ngăn state transition trùng |

Nên lưu fixture đã được làm sạch cho button, select, modal và enterprise context. Không dùng raw payload production chứa thông tin người dùng thật làm fixture. Test parser riêng với body form-urlencoded để bảo đảm trường `payload` được decode đúng sau khi xác minh chữ ký.

## Checklist trước khi phát hành

- [ ] Endpoint nhận đúng `application/x-www-form-urlencoded` cho Interactivity.
- [ ] Chữ ký Slack được xác minh trên raw body trước khi decode trường `payload`.
- [ ] `api_app_id`, `team.id`, `enterprise.id` và `is_enterprise_install` được kiểm tra theo installation.
- [ ] Actor được lấy từ `user.id`, không nhầm với `message.user`.
- [ ] `channel`, `container` và `message` được xử lý theo loại surface; field có thể thiếu.
- [ ] Phân biệt `message.ts`, `container.message_ts`, `message.thread_ts` và `action_ts`.
- [ ] `action_id` dùng định tuyến; `block_id` định vị block; `value` được kiểm tra với dữ liệu nguồn.
- [ ] Các loại select/input đọc đúng `selected_option`, `selected_options` hoặc `state.values`.
- [ ] `view` context được xử lý riêng cho modal; `private_metadata` không chứa secret.
- [ ] `trigger_id` được dùng ngay và không lưu để xử lý nền.
- [ ] `response_url` được bảo vệ như capability URL và không ghi vào log.
- [ ] Command nội bộ chỉ lưu field cần thiết, có idempotency và audit.
- [ ] Business service kiểm tra quyền và trạng thái trước khi thực hiện hành động.
- [ ] Có fixture và test cho button, select, modal, thread, enterprise và click lặp.

## Kết luận

Payload `block_actions` cung cấp context về app, workspace/enterprise, người nhấn, action và message hoặc view chứa interactive element. Dùng `api_app_id`, `team.id`, `enterprise.id` và `is_enterprise_install` để xác định đúng installation; dùng `user.id` làm actor của thao tác; dùng `action_id` để định tuyến handler; dùng `container`/`message` hoặc `view` để xác định nơi tương tác. Phân biệt message timestamp với thread root và action timestamp, đồng thời đọc dữ liệu select/input theo đúng schema. Trong Java/Spring, xác minh chữ ký trên raw form body trước khi parse JSON, chuẩn hóa payload thành command nội bộ, kiểm tra quyền và trạng thái nghiệp vụ, rồi xử lý idempotent. `trigger_id` và `response_url` là capability tạm thời cần được bảo vệ, không phải dữ liệu định danh hoặc credential lưu lâu dài.
