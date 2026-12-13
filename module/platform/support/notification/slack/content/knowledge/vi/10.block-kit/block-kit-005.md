# Actions, button và liên kết đến thao tác nghiệp vụ

## Button biến thông điệp thành điểm bắt đầu của một thao tác

Block Kit không chỉ trình bày thông tin. Một thông điệp có thể kèm button để người nhận mở trang xử lý, xác nhận đã tiếp nhận cảnh báo, nhận phụ trách ticket hoặc yêu cầu hệ thống thực hiện một hành động nghiệp vụ. Với ứng dụng Java/Spring, cần thiết kế cả hai phần: payload hiển thị trong Slack và backend nhận, xác thực, xử lý tương tác.

Có hai kiểu hành vi thường gặp:

1. **Mở liên kết:** button điều hướng người dùng tới một trang trong ứng dụng nghiệp vụ, ví dụ trang chi tiết ticket. Trang đích tự xác thực người dùng và kiểm tra quyền trước khi hiển thị hoặc thay đổi dữ liệu.
2. **Gửi tương tác về backend:** button gửi một `block_actions` payload tới Request URL đã cấu hình trong Slack app. Backend xác minh request, kiểm tra quyền và trạng thái nghiệp vụ rồi mới thực hiện thao tác.

Khi Interactivity được bật, thao tác nhấn button được gửi về Request URL dưới dạng interaction; nếu button đồng thời có `url`, Slack cũng mở địa chỉ đó trong trình duyệt. Vì vậy, một button có thể vừa mở trang vừa tạo sự kiện tương tác để backend ghi nhận hoặc điều phối tiếp. Dù chọn kiểu nào, việc người dùng nhấn button cũng không tự chứng minh họ có quyền thay đổi dữ liệu. Backend của hệ thống nguồn luôn phải kiểm tra danh tính, quyền và trạng thái hiện tại.

```mermaid
flowchart TD
    A[Ứng dụng Java/Spring tạo cảnh báo] --> B[Slack message với Block Kit]
    B --> C{Người nhận chọn button}
    C -->|Mở trang| D[Trình duyệt mở URL nghiệp vụ]
    D --> E[Ứng dụng xác thực và kiểm tra quyền]
    C -->|Thao tác trong Slack| F[Slack gửi block_actions]
    F --> G[Backend xác minh chữ ký và payload]
    G --> H[Kiểm tra user, quyền và trạng thái nghiệp vụ]
    H --> I[Thực hiện lệnh và cập nhật kết quả]
```

## Cấu trúc button trong Block Kit

Button là một Block Kit element có `type: "button"`. Button thường xuất hiện trong `actions` block hoặc làm accessory của `section` block. Các thuộc tính quan trọng gồm:

| Thuộc tính | Vai trò |
|---|---|
| `type` | Luôn là `button` đối với button element |
| `text` | Nhãn hiển thị; dùng text object kiểu `plain_text` |
| `action_id` | Tên định danh ổn định để backend biết hành động nào được nhấn |
| `value` | Dữ liệu ngắn gắn với action, thường là mã tham chiếu nghiệp vụ |
| `url` | Địa chỉ được mở khi người dùng nhấn button có liên kết |
| `style` | Nhấn mạnh giao diện, thường dùng `primary` hoặc `danger` khi phù hợp |
| `confirm` | Hiển thị hộp thoại xác nhận trước khi tiếp tục hành động |
| `accessibility_label` | Nhãn hỗ trợ công nghệ trợ năng khi nhãn trực quan chưa đủ rõ |

`action_id` nên được coi như tên sự kiện trong hợp đồng giữa Block Kit và backend, ví dụ `ticket_acknowledge` hoặc `ticket_assign_to_me`. Không tạo một action ID mới ngẫu nhiên cho mỗi thông điệp nếu backend cần nhận diện cùng một loại thao tác qua nhiều message. Có thể dùng `block_id` để nhận diện block cụ thể; khi cần cập nhật message, hãy quản lý các ID này nhất quán.

`value` thường chứa mã ticket hoặc correlation key, chẳng hạn `SUP-4821`. Đây là dữ liệu do payload gửi lại, không phải bằng chứng phân quyền. Không đặt bot token, webhook URL, session token, thông tin cá nhân hoặc quyết định nghiệp vụ đáng tin cậy vào `value`.

### Ví dụ actions block

Thông điệp cảnh báo có thể cung cấp nút mở ticket và nút nhận xử lý:

```json
{
  "text": "Ticket SUP-4821 cần được xử lý",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Ticket SUP-4821 cần được xử lý*\nMức độ: *P1*\nTrạng thái: Open"
      }
    },
    {
      "type": "actions",
      "block_id": "ticket_actions_sup_4821",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Mở ticket"
          },
          "action_id": "ticket_open",
          "url": "https://support.example.com/tickets/SUP-4821"
        },
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Nhận xử lý"
          },
          "action_id": "ticket_acknowledge",
          "value": "SUP-4821",
          "style": "primary"
        }
      ]
    }
  ]
}
```

`ticket_open` cung cấp đường dẫn tới trang nghiệp vụ. Trang đó vẫn phải yêu cầu đăng nhập và kiểm tra quyền xem ticket. `ticket_acknowledge` là hành động tương tác cần backend nhận và xử lý; giá trị `SUP-4821` chỉ giúp backend tìm ticket tương ứng.

### Button trong section accessory

Nếu chỉ có một hành động phụ, có thể đặt button làm accessory trong `section` để bố cục gọn hơn:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Tác vụ đồng bộ thất bại*\nJob: `daily-customer-sync`"
  },
  "accessory": {
    "type": "button",
    "text": {
      "type": "plain_text",
      "text": "Xem lần chạy"
    },
    "action_id": "job_open_run",
    "url": "https://ops.example.com/jobs/daily-customer-sync/runs/latest"
  }
}
```

Chọn `actions` block khi cần nhóm nhiều nút hoặc tách các lựa chọn rõ ràng. Dùng accessory khi một hành động gắn trực tiếp với phần nội dung tương ứng. Không thêm nhiều nút chỉ để trang trí; mỗi nút nên có mục đích và kết quả người dùng hiểu được.

## Phân biệt button mở URL và button thực hiện lệnh

Button có `url` phù hợp để mở trang chi tiết, màn hình phê duyệt hoặc trang theo dõi trong ứng dụng. Khi người dùng mở trang, ứng dụng web cần xác thực phiên đăng nhập, kiểm tra quyền truy cập đối tượng và bảo vệ các thao tác thay đổi dữ liệu bằng cơ chế bảo mật của chính ứng dụng.

Button không có URL nhưng có `action_id` thường được dùng để gửi lệnh về backend Slack Interactivity. Ví dụ:

- `ticket_acknowledge`: ghi nhận người phụ trách đã tiếp nhận ticket.
- `ticket_assign_to_me`: yêu cầu hệ thống gán ticket cho người đang nhấn.
- `incident_resolve`: yêu cầu đóng sự cố sau khi kiểm tra điều kiện.
- `deployment_approve`: yêu cầu phê duyệt một lần triển khai.

Tên `action_id` phải mô tả hành động, còn backend quyết định hành động đó có được phép thực hiện trong trạng thái hiện tại hay không. Ví dụ `incident_resolve` không được tự động chuyển sự cố sang resolved chỉ vì payload có action ID đó.

Không dùng URL chứa token bí mật để biến link thành cơ chế xác thực. Không nhúng thông tin nhạy cảm vào query string vì URL có thể xuất hiện trong lịch sử trình duyệt, log proxy hoặc hệ thống phân tích. Dùng ID tham chiếu không nhạy cảm và để trang đích xác thực người dùng bằng session/OAuth phù hợp.

## Bật Slack Interactivity và cấu hình Request URL

Để nhận click event từ button, Slack app cần bật **Interactivity & Shortcuts** và cấu hình **Request URL** trỏ tới endpoint HTTPS có thể truy cập từ Slack. Endpoint thường nằm trong backend Java/Spring, ví dụ:

```text
https://api.example.com/integrations/slack/interactions
```

Slack gửi HTTP POST tới Request URL khi người dùng tương tác với Block Kit element. Body thường được mã hóa dạng `application/x-www-form-urlencoded`, trong đó trường `payload` chứa JSON của interaction. Với button, payload có `type: "block_actions"` và mảng `actions` mô tả phần tử được nhấn.

Một payload rút gọn có thể có dạng:

```json
{
  "type": "block_actions",
  "user": {
    "id": "U012ABCDEF"
  },
  "team": {
    "id": "T01234567"
  },
  "channel": {
    "id": "C0123456789"
  },
  "message": {
    "ts": "1734000000.000100"
  },
  "actions": [
    {
      "action_id": "ticket_acknowledge",
      "block_id": "ticket_actions_sup_4821",
      "value": "SUP-4821",
      "action_ts": "1734000010.000200",
      "type": "button"
    }
  ]
}
```

Payload thực tế có thể chứa thêm các trường như `container`, `response_url`, `trigger_id` hoặc metadata tùy loại tương tác. Chỉ đọc các trường cần thiết theo schema Slack hiện hành; không giả định mọi payload đều có cùng tập trường.

### Xác minh chữ ký request của Slack

Không tin cậy request chỉ vì nó gọi đúng URL. Backend phải xác minh chữ ký bằng **Signing Secret** của Slack app trước khi xử lý payload. Slack gửi các header `X-Slack-Signature` và `X-Slack-Request-Timestamp`.

Quy trình xác minh:

1. Đọc nguyên vẹn raw request body dưới dạng byte trước khi parse form hoặc JSON.
2. Kiểm tra timestamp request có nằm trong khoảng thời gian chấp nhận được, thường giới hạn độ lệch khoảng 5 phút, để giảm nguy cơ replay.
3. Tạo chuỗi ký theo định dạng `v0:{timestamp}:{raw_body}`.
4. Tính HMAC-SHA256 bằng Signing Secret và thêm tiền tố `v0=` vào chữ ký hex.
5. So sánh chữ ký nhận được với chữ ký tính toán bằng phép so sánh constant-time.
6. Chỉ parse và xử lý `payload` sau khi chữ ký hợp lệ.

Không xác minh chữ ký trên JSON đã parse rồi serialize lại, vì chuỗi byte có thể khác body Slack đã ký. Không ghi Signing Secret hoặc chữ ký đầy đủ vào log. Signing Secret là secret riêng của app; nó khác bot token và Incoming Webhook URL.

## Xử lý interaction trong Java/Spring

Endpoint tương tác cần làm ít việc đồng bộ nhất có thể. Slack yêu cầu ứng dụng phản hồi nhanh, thông thường trong khoảng 3 giây. Nếu nghiệp vụ cần gọi nhiều service hoặc cập nhật cơ sở dữ liệu lâu, hãy xác minh request, kiểm tra cấu trúc cơ bản, đưa lệnh vào hàng đợi rồi trả HTTP 200 xác nhận đã nhận. Worker nền tiếp tục xử lý và cập nhật thông điệp sau.

Ví dụ cấu trúc controller ở mức minh họa:

```java
@RestController
@RequestMapping("/integrations/slack")
public class SlackInteractionController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackInteractionParser parser;
    private final SlackInteractionQueue queue;

    @PostMapping(
        path = "/interactions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp) {

        signatureVerifier.verify(rawBody, timestamp, signature);
        SlackInteraction interaction = parser.parseFormPayload(rawBody);
        queue.publish(interaction);
        return ResponseEntity.ok().build();
    }
}
```

`parseFormPayload` phải giải mã đúng trường form `payload` sau khi xác minh chữ ký trên raw body. `SlackSignatureVerifier` cần kiểm tra timestamp, HMAC-SHA256 và constant-time comparison như mô tả ở trên. Đây là khung minh họa; cần bổ sung xử lý ngoại lệ, giới hạn kích thước body, xác thực schema và cấu hình bảo mật phù hợp với ứng dụng.

Không để Spring Security CSRF mặc định chặn endpoint Slack trước khi xác minh chữ ký. Nếu cần loại endpoint này khỏi CSRF token dành cho trình duyệt, chỉ loại trừ đúng route tích hợp Slack và thay bằng kiểm tra chữ ký Slack; không tắt CSRF toàn bộ ứng dụng.

### Định tuyến action về lệnh nghiệp vụ

Sau khi xác minh request, backend đọc `action_id` để chọn handler. Ví dụ:

```java
public void handle(SlackInteraction interaction) {
    for (SlackAction action : interaction.actions()) {
        switch (action.actionId()) {
            case "ticket_acknowledge" -> ticketService.acknowledge(
                action.value(), interaction.userId()
            );
            case "ticket_assign_to_me" -> ticketService.assignToUser(
                action.value(), interaction.userId()
            );
            default -> auditService.recordUnsupportedAction(
                action.actionId(), interaction.teamId()
            );
        }
    }
}
```

Ví dụ trên giả định `interaction` đã được parse và xác thực. Trong thực tế, handler phải kiểm tra `teamId` có thuộc workspace được cấu hình, `userId` có phải thành viên được phép thao tác, channel/message có thuộc ngữ cảnh hợp lệ và ticket vẫn tồn tại. Không tin `value` như dữ liệu có thẩm quyền; dùng nó để tra cứu đối tượng trong hệ thống nguồn rồi kiểm tra quyền và trạng thái hiện tại.

## Bảo vệ thao tác nghiệp vụ

Button có thể kích hoạt thay đổi quan trọng. Backend nên áp dụng các kiểm tra tương tự một API nghiệp vụ thông thường:

- **Xác thực nguồn request:** xác minh chữ ký Slack trên raw body và timestamp để chống giả mạo/replay.
- **Kiểm tra workspace:** chỉ chấp nhận `team.id`/workspace nằm trong danh sách đã cấu hình.
- **Kiểm tra người dùng:** xác định user ID và ánh xạ tới tài khoản nội bộ; kiểm tra vai trò, quyền và phạm vi dữ liệu.
- **Kiểm tra đối tượng:** tải ticket/sự cố từ hệ thống nguồn bằng ID tham chiếu; không tin trạng thái, người phụ trách hoặc số tiền được gửi trong `value`.
- **Kiểm tra trạng thái hiện tại:** chỉ cho phép transition hợp lệ. Ví dụ, ticket đã đóng không thể được nhận xử lý lại nếu quy trình không cho phép.
- **Chống xử lý trùng:** dùng khóa idempotency phù hợp, chẳng hạn kết hợp message/action timestamp và action ID, hoặc mã lệnh nghiệp vụ được lưu duy nhất.
- **Audit:** ghi lại ai yêu cầu hành động nào, trên đối tượng nào, kết quả và thời điểm; không ghi secret hoặc dữ liệu nhạy cảm không cần thiết.
- **Giới hạn tốc độ:** giới hạn tương tác theo user, workspace hoặc loại thao tác để giảm lạm dụng.

Hộp thoại `confirm` có thể giúp người dùng tránh bấm nhầm nút xóa hoặc đóng sự cố. Đây chỉ là xác nhận giao diện; backend vẫn phải xác minh quyền và điều kiện nghiệp vụ. `style: "danger"` cũng chỉ làm nổi bật rủi ro về mặt hiển thị, không tạo ra một lớp bảo vệ kỹ thuật.

### Ví dụ confirm cho hành động nhạy cảm

```json
{
  "type": "button",
  "text": {
    "type": "plain_text",
    "text": "Đóng sự cố"
  },
  "action_id": "incident_resolve",
  "value": "INC-2048",
  "style": "danger",
  "confirm": {
    "title": {
      "type": "plain_text",
      "text": "Xác nhận đóng sự cố?"
    },
    "text": {
      "type": "mrkdwn",
      "text": "Chỉ đóng khi nguyên nhân đã được xử lý và dịch vụ hoạt động ổn định."
    },
    "confirm": {
      "type": "plain_text",
      "text": "Đóng sự cố"
    },
    "deny": {
      "type": "plain_text",
      "text": "Quay lại"
    }
  }
}
```

Hộp thoại giúp người nhận hiểu hậu quả trước khi xác nhận. Khi Slack gửi interaction sau thao tác xác nhận, backend vẫn phải kiểm tra quyền đóng sự cố, trạng thái hiện tại và các điều kiện như checklist hậu sự cố.

## Phản hồi sau khi người dùng nhấn button

Sau khi nhận `block_actions`, backend cần xác nhận request trong thời hạn Slack yêu cầu. Sau đó, có thể cập nhật trải nghiệm theo một trong các cách:

1. **Cập nhật message bằng Web API:** dùng `chat.update` với channel và timestamp của message để thay button bằng trạng thái mới, ví dụ “Đã được tiếp nhận bởi …”. Bot cần quyền phù hợp và phải truy cập được conversation.
2. **Phản hồi qua `response_url`:** với các interaction payload hỗ trợ trường này, dùng URL phản hồi theo thời hạn và giới hạn Slack quy định để gửi phản hồi hoặc cập nhật message. Xem URL này như thông tin nhạy cảm trong thời gian hiệu lực; không ghi vào log.
3. **Gửi thông điệp riêng:** dùng cơ chế phù hợp để thông báo kết quả cho người nhấn nếu nghiệp vụ cần xác nhận cá nhân.

Nếu xử lý bất đồng bộ, có thể trả HTTP 200 ngay sau khi enqueue thành công rồi worker nền gọi `chat.update`. Nếu enqueue thất bại, không trả thành công giả; ghi nhận lỗi và có cơ chế retry/quan sát phù hợp. Không giữ request mở để chờ một tác vụ dài vượt quá thời gian phản hồi Slack.

Một thông điệp cập nhật nên thể hiện kết quả rõ ràng và tránh để lại nút đã hết hiệu lực. Ví dụ sau khi ticket được nhận xử lý, backend có thể thay actions block bằng dòng “Đã nhận xử lý bởi @user” và lưu message timestamp để các cập nhật tiếp theo dùng đúng message.

## URL nghiệp vụ cần an toàn và hữu ích

Button mở trang nên dẫn tới một route cụ thể, ví dụ `/tickets/SUP-4821`, `/incidents/INC-2048` hoặc trang deployment. URL nên:

- Dùng HTTPS và hostname chính thức của ứng dụng.
- Không chứa token truy cập, mật khẩu, webhook URL hoặc dữ liệu cá nhân trong query string.
- Không cho phép người dùng điều khiển hostname tùy ý; kiểm tra allowlist để tránh open redirect.
- Dùng ID tham chiếu không nhạy cảm; trang đích tự xác thực và kiểm tra quyền đối với đối tượng.
- Có đường xử lý khi đối tượng đã bị xóa, đóng hoặc người dùng không còn quyền truy cập.

Nếu cần mở trang theo môi trường, tạo URL từ cấu hình base URL đáng tin cậy thay vì nhận URL đầy đủ từ dữ liệu sự kiện không tin cậy. Ví dụ, ứng dụng có thể ghép base URL đã cấu hình với ticket ID đã được xác thực theo pattern.

## Chọn cách tương tác phù hợp

| Nhu cầu | Thành phần phù hợp | Cách backend xử lý |
|---|---|---|
| Mở trang chi tiết ticket | Button có `url` | Trang web xác thực phiên và quyền xem ticket |
| Đánh dấu đã tiếp nhận | Button có `action_id` và `value` | Nhận `block_actions`, kiểm tra user và cập nhật ticket |
| Gán ticket cho người nhấn | Button tương tác | Ánh xạ Slack user ID sang tài khoản nội bộ rồi kiểm tra quyền gán |
| Đóng sự cố | Button tương tác kèm `confirm` | Kiểm tra vai trò, điều kiện đóng và chống thao tác trùng |
| Chọn một trong nhiều trạng thái | Dùng select/menu hoặc nhiều button có ngữ nghĩa rõ | Kiểm tra giá trị lựa chọn với enum và state machine nghiệp vụ |
| Mở trang phê duyệt deployment | Button URL | Trang phê duyệt yêu cầu đăng nhập và quyền phê duyệt độc lập |

Không nên tạo button cho một thao tác mà backend chưa có quy tắc xác thực và xử lý kết quả. Nút chỉ nên xuất hiện khi người nhận hiểu được điều gì sẽ xảy ra sau khi nhấn.

## Kiểm thử end-to-end cho button

Kiểm thử không dừng ở việc JSON Block Kit hợp lệ. Cần xác minh toàn bộ đường đi từ message đến backend và hệ thống nguồn.

Các tình huống nên kiểm thử:

1. Slack app bật Interactivity và Request URL HTTPS hoạt động từ bên ngoài.
2. Request hợp lệ có chữ ký đúng được nhận; chữ ký sai hoặc timestamp quá cũ bị từ chối.
3. Raw body được xác minh trước khi parse form payload; URL-encoded `payload` được giải mã chính xác.
4. `action_id` được ánh xạ đúng handler; action không được hỗ trợ không làm thay đổi dữ liệu nghiệp vụ.
5. Workspace hoặc user không nằm trong allowlist không được phép thực hiện thao tác.
6. Người dùng không có quyền không thể gán, đóng hoặc phê duyệt đối tượng chỉ bằng cách nhấn button.
7. `value` bị sửa hoặc trỏ tới đối tượng khác không vượt qua kiểm tra quyền và trạng thái.
8. Nhấn button lặp lại không tạo thao tác trùng; xử lý idempotent theo quy tắc nghiệp vụ.
9. Endpoint phản hồi nhanh trong giới hạn Slack; tác vụ dài được xử lý bất đồng bộ.
10. Message được cập nhật đúng channel và timestamp sau khi thao tác hoàn tất.
11. URL mở trang dùng HTTPS, hostname được phép và không chứa secret.
12. Log/audit không ghi Signing Secret, token, `response_url` hoặc dữ liệu nhạy cảm.

Nên thử trên workspace staging với một Slack app riêng. Dùng dữ liệu ticket/sự cố giả lập, kiểm tra cả trường hợp thành công, hết quyền, trạng thái đã thay đổi và request bị gửi lại.

## Kết luận

Block Kit button tạo lối đi từ thông điệp Slack tới trang hoặc thao tác nghiệp vụ. Button có URL giúp mở trang xử lý; button có `action_id` gửi interaction payload về backend khi Slack Interactivity được bật và Request URL đã cấu hình. Ứng dụng Java/Spring cần xác minh chữ ký trên raw body, phản hồi nhanh, kiểm tra workspace, user, quyền và trạng thái đối tượng, rồi xử lý idempotent. `value`, `confirm` và `style` hỗ trợ truyền ngữ cảnh hoặc trải nghiệm người dùng nhưng không thay thế kiểm tra bảo mật ở backend. Thiết kế đúng các lớp này giúp cảnh báo Slack trở thành công cụ phối hợp có thể kiểm soát, thay vì một nút bấm có thể thay đổi dữ liệu ngoài ý muốn.
