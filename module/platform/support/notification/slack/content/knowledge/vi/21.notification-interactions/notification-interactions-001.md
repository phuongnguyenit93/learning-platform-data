# Khi nào cần nút xác nhận, nhận xử lý hoặc mở trang nghiệp vụ

Một thông báo Slack có thể chỉ cần cung cấp thông tin, nhưng một số tình huống cần người nhận thực hiện bước tiếp theo ngay trong channel. Block Kit buttons giúp người dùng xác nhận đã thấy cảnh báo, nhận trách nhiệm xử lý hoặc mở đúng trang nghiệp vụ liên quan. Chọn đúng loại tương tác giúp nhóm phản hồi nhanh và giảm việc trao đổi thủ công.

Ba hành động này có ý nghĩa khác nhau. **Xác nhận** ghi nhận một người đã tiếp nhận thông tin; **nhận xử lý** chuyển quyền sở hữu công việc cho một người; **mở trang nghiệp vụ** chỉ điều hướng người dùng tới hệ thống nguồn. Không nên dùng một nút chung như “OK” để đại diện cho cả ba trạng thái.

## 1. Khi nào thông báo cần nút?

Chỉ thêm nút khi có một hành động rõ ràng, có giá trị ngay tại thời điểm đọc thông báo và ứng dụng biết cách xử lý kết quả. Nếu thông báo chỉ để cung cấp thông tin, một message text hoặc Block Kit không tương tác thường dễ đọc hơn.

| Tình huống | Nên dùng gì? | Vì sao |
|---|---|---|
| Người trực cần xác nhận đã nhìn thấy cảnh báo | Nút “Đã xác nhận” | Ghi nhận người xác nhận và thời điểm, giúp nhóm biết cảnh báo đã được tiếp nhận |
| Một người cần nhận quyền phụ trách ticket/incident | Nút “Nhận xử lý” | Gán owner có kiểm soát và tránh nhiều người cùng tưởng người khác đang xử lý |
| Người nhận cần xem hồ sơ, dashboard hoặc chi tiết incident | Nút liên kết “Mở incident” | Điều hướng đến nguồn dữ liệu đầy đủ mà không nhồi nội dung dài vào Slack |
| Thông báo chỉ là cập nhật trạng thái, không cần phản hồi | Không cần nút | Tránh tạo tương tác thừa và làm message phức tạp |
| Công việc cần biểu mẫu dài, nhiều lựa chọn hoặc phê duyệt nhiều bước | Mở trang nghiệp vụ hoặc workflow riêng | Slack message nên là điểm vào nhanh; quy trình phức tạp cần giao diện và kiểm soát quyền đầy đủ |

Một quy tắc thực tế: nếu người nhận không cần làm gì, đừng thêm nút. Nếu chỉ cần mở thêm thông tin, dùng link. Nếu cần ghi nhận một hành động có tác động tới trạng thái nghiệp vụ, dùng nút tương tác và xử lý ở backend.

## 2. Phân biệt xác nhận, nhận xử lý và mở trang

### Xác nhận đã thấy (acknowledge)

Nút xác nhận trả lời câu hỏi: “Có người đã tiếp nhận cảnh báo này chưa?” Ví dụ, người trực nhấn “Đã xác nhận” để ghi lại rằng họ đã nhìn thấy cảnh báo lỗi thanh toán.

Thông tin nên được lưu gồm:

- ID cảnh báo hoặc incident.
- Slack user ID của người xác nhận.
- Thời điểm xác nhận ở hệ thống.
- Channel và message tham chiếu nếu cần liên kết với thông báo.
- Kết quả xử lý của lần nhấn, ví dụ `ACKNOWLEDGED` hoặc `ALREADY_ACKNOWLEDGED`.

Xác nhận không có nghĩa là người đó đã nhận trách nhiệm xử lý, đã khắc phục sự cố hoặc đã đóng incident. Nếu quy trình cần cả hai, lưu hai trạng thái riêng.

### Nhận xử lý (claim/assign)

Nút “Nhận xử lý” trả lời câu hỏi: “Ai chịu trách nhiệm chính cho công việc này?” Khi nhấn, backend cần kiểm tra trạng thái hiện tại và gán owner theo chính sách.

Ví dụ, hai kỹ sư cùng nhấn gần như đồng thời. Backend phải bảo đảm chỉ một người thắng thao tác claim đầu tiên nếu quy trình yêu cầu một owner duy nhất. Không dựa vào việc Slack hiển thị nút hay thứ tự request đến frontend để quyết định người nhận việc.

Claim thường cần lưu owner, thời điểm nhận, trạng thái ticket/incident và lịch sử thay đổi. Nếu công việc đã có owner, backend phải trả kết quả “Đã được nhận bởi …” hoặc cho phép chuyển giao theo quy trình riêng. Không âm thầm ghi đè owner hiện tại.

### Mở trang nghiệp vụ (open page)

Nút liên kết chỉ điều hướng người dùng tới một trang như incident detail, ticket, deployment hoặc dashboard. Nó không tự xác nhận đã đọc, không gán owner và không thay đổi trạng thái nghiệp vụ.

Trang đích vẫn phải xác thực người dùng và kiểm tra quyền truy cập. Việc người dùng nhìn thấy một URL trong Slack không có nghĩa họ có quyền xem dữ liệu. Không nhúng token, password hoặc dữ liệu nhạy cảm vào query string của URL.

## 3. Chọn nút theo mức độ tác động

Hãy dùng nhãn mô tả chính xác kết quả mà thao tác sẽ tạo ra.

| Nhãn nút | Ý nghĩa cần thực hiện ở backend | Điều không nên ngụ ý |
|---|---|---|
| “Đã xác nhận” | Ghi nhận người dùng đã tiếp nhận cảnh báo | Không đồng nghĩa sự cố đã được xử lý |
| “Nhận xử lý” | Gán người nhấn làm owner nếu đủ điều kiện | Không đồng nghĩa sự cố đã được khắc phục |
| “Mở incident” | Mở trang chi tiết incident | Không đồng nghĩa người dùng đã nhận trách nhiệm |
| “Đóng incident” | Thay đổi trạng thái sang đóng nếu policy cho phép | Không nên đặt cạnh acknowledge mà không giải thích điều kiện |
| “Hủy triển khai” | Thực hiện thao tác có tác động lớn | Cần xác nhận bổ sung và kiểm tra quyền chặt chẽ |

Nút có tác động không thể đảo ngược hoặc gây ảnh hưởng lớn nên có hộp xác nhận (confirmation dialog), chẳng hạn hủy triển khai hoặc đóng incident. Với thao tác đơn giản và có thể sửa lại như acknowledge, hộp xác nhận thường chỉ làm chậm người dùng.

## 4. Dùng Block Kit `actions` và `button`

Block Kit dùng block `actions` để nhóm các element tương tác như button, select menu hoặc date picker. Một button thường có các trường:

- `type: "button"`.
- `text`: nhãn hiển thị, thường là text object `plain_text`.
- `action_id`: định danh hành động mà ứng dụng đăng ký handler.
- `value`: dữ liệu tham chiếu do ứng dụng gửi kèm và nhận lại khi người dùng nhấn.
- `style`: gợi ý hiển thị như `primary` hoặc `danger`.
- `url`: URL để mở trang khi button được dùng như link.
- `confirm`: hộp xác nhận trước khi thực hiện hành động.

Ví dụ một cảnh báo có nút xác nhận, nhận xử lý và mở incident:

```json
{
  "text": "[PRODUCTION] Incident INC-842 cần được tiếp nhận. Hãy xác nhận hoặc nhận xử lý.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Cảnh báo thanh toán"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Tỷ lệ lỗi thanh toán vượt ngưỡng. Incident: *INC-842*\nMức độ: *High*"
      }
    },
    {
      "type": "actions",
      "block_id": "incident_INC-842_actions_v1",
      "elements": [
        {
          "type": "button",
          "action_id": "incident_acknowledge",
          "text": {"type": "plain_text", "text": "Đã xác nhận"},
          "value": "INC-842"
        },
        {
          "type": "button",
          "action_id": "incident_claim",
          "text": {"type": "plain_text", "text": "Nhận xử lý"},
          "value": "INC-842",
          "style": "primary"
        },
        {
          "type": "button",
          "text": {"type": "plain_text", "text": "Mở incident"},
          "url": "https://ops.example.com/incidents/INC-842"
        }
      ]
    }
  ]
}
```

Hai nút đầu là hành động tương tác vì có `action_id`; Slack gửi interaction payload về Request URL của app khi người dùng nhấn. Nút “Mở incident” là link button; nó điều hướng trình duyệt tới trang nghiệp vụ và không nên được coi là bằng chứng người dùng đã acknowledge hoặc claim.

`value` nên chứa ID tham chiếu ngắn, không chứa toàn bộ object nghiệp vụ hoặc thông tin bí mật. Backend phải tra cứu dữ liệu và kiểm tra quyền dựa trên danh tính, workspace và trạng thái hiện tại.

## 5. Cấu hình Interactivity trong Slack app

Để xử lý button action, cần bật Interactivity trong cấu hình Slack app và cung cấp Request URL mà Slack có thể gọi. URL này thường trỏ đến endpoint Bolt/Servlet đã triển khai, ví dụ:

```text
https://notify.example.com/slack/events
```

Ứng dụng phải xác minh chữ ký request bằng Signing Secret trước khi tin payload. Với Bolt for Java, middleware `RequestVerification` được bật theo mặc định trong cấu hình thông thường. Không tắt xác minh chữ ký để làm cho button test hoạt động.

Nếu ứng dụng đã nhận slash command hoặc Events API qua cùng endpoint Bolt, có thể dùng chung Request URL cho các loại tương tác mà Slack gửi đến app. Đảm bảo proxy/gateway không làm thay đổi raw request body hoặc loại bỏ header chữ ký.

Nút tương tác cần endpoint công khai qua HTTPS ở HTTP mode. Với môi trường local, dùng tunnel HTTPS có kiểm soát để Slack gửi request đến máy phát triển. Không dùng Incoming Webhook URL làm Request URL nhận tương tác; webhook URL là đích gửi, còn Request URL là endpoint nhận request.

## 6. Xử lý button action bằng Bolt for Java

Bolt cho phép đăng ký handler theo `action_id`. Ví dụ dưới đây đọc ID incident, Slack user ID và channel rồi thực hiện acknowledge:

```java
app.blockAction("incident_acknowledge", (req, ctx) -> {
    var payload = req.getPayload();
    var action = payload.getActions().get(0);

    String incidentId = action.getValue();
    String slackUserId = payload.getUser().getId();
    String channelId = payload.getChannel().getId();
    String messageTs = payload.getMessage().getTs();

    acknowledgementService.acknowledge(
        incidentId,
        slackUserId,
        channelId,
        messageTs
    );

    return ctx.ack();
});
```

Ví dụ dùng Java hiện đại với `var`; với JDK cũ, khai báo kiểu cụ thể theo Slack Java SDK đang pin. `acknowledgementService` là service nghiệp vụ do ứng dụng định nghĩa. Trước khi ghi nhận, service cần xác minh incident tồn tại, thuộc workspace hợp lệ, message thực sự tham chiếu incident đó và người dùng được phép acknowledge.

### Acknowledge nhanh, cập nhật message sau

Slack yêu cầu app acknowledge interaction trong thời hạn ngắn, thường là 3 giây. Không gọi một dịch vụ chậm, chờ lock dài hoặc chạy workflow nhiều bước trước khi `ctx.ack()`.

Nếu thao tác DB có thể hoàn tất nhanh, thực hiện một transaction ngắn rồi ack. Nếu công việc cần xử lý lâu, ghi một command/job bền vững vào queue trước khi ack, sau đó worker thực hiện phần còn lại. Sau khi có kết quả, ứng dụng có thể cập nhật message bằng `chat.update` hoặc gửi phản hồi riêng phù hợp.

Không ack thành công trước khi đã ghi nhận được command bền vững nếu người dùng mong đợi thao tác chắc chắn được xử lý. Nếu queue/DB không sẵn sàng, trả lỗi phù hợp và ghi log thay vì báo “Đã nhận” rồi làm mất yêu cầu.

## 7. Xử lý nút “Nhận xử lý” an toàn khi nhiều người nhấn

Nút claim có thể được nhiều thành viên nhấn gần như cùng lúc. Backend phải quyết định một cách nguyên tử ai là owner. Không đọc owner rồi ghi owner bằng hai câu lệnh tách rời mà không có transaction/điều kiện, vì hai request có thể cùng thấy công việc chưa được nhận.

Ví dụ SQL dùng conditional update:

```sql
UPDATE incident
SET owner_slack_user_id = :slackUserId,
    claimed_at = CURRENT_TIMESTAMP,
    status = 'IN_PROGRESS'
WHERE incident_id = :incidentId
  AND status = 'OPEN'
  AND owner_slack_user_id IS NULL;
```

Nếu số dòng cập nhật là `1`, người dùng hiện tại đã claim thành công. Nếu là `0`, incident có thể đã được người khác nhận, đã đóng hoặc không còn ở trạng thái cho phép claim. Backend cần đọc trạng thái hiện tại và trả phản hồi rõ ràng.

Một cách xử lý khác là transaction với optimistic locking (`@Version`) hoặc row lock. Dù dùng cách nào, thao tác claim cần có tính nguyên tử và idempotent theo chính sách nghiệp vụ.

Không cập nhật owner chỉ vì payload có `value: "INC-842"`. Hãy xác minh:

- `team_id`/workspace thuộc installation hợp lệ.
- `channel_id` và `message.ts` khớp với thông báo của incident.
- `action_id` nằm trong allowlist của app.
- Incident còn mở và người dùng có quyền nhận xử lý.
- User ID trong payload là danh tính Slack đã được xác thực.
- Request chưa được xử lý trước đó hoặc thao tác lặp có thể trả cùng kết quả an toàn.

## 8. Idempotency và xử lý click lặp

Người dùng có thể nhấn nút hai lần, Slack có thể gửi lại request hoặc mạng khiến client không biết lần nhấn đầu đã được xử lý chưa. Ứng dụng cần tránh tạo nhiều hành động nghiệp vụ cho cùng một tương tác.

Có thể tạo khóa deduplication nội bộ từ các trường đã xác thực như:

```text
team_id + channel_id + message_ts + user_id + action_id + action_ts
```

Lưu khóa với unique constraint để chỉ một request được xử lý. Nếu cùng interaction đến lần nữa, trả ack và không lặp side effect. Khóa này là cơ chế nội bộ; không phải idempotency key do Slack bảo đảm cho mọi workflow.

Với acknowledge, thao tác có thể được thiết kế idempotent: cùng một user nhấn lại không tạo thêm bản ghi acknowledge mới. Với claim, nếu owner đã là chính người đó, trả “Bạn đã nhận xử lý”; nếu owner là người khác, trả “Đã được nhận bởi …” theo chính sách hiển thị.

## 9. Phản hồi kết quả sau khi nhấn

Sau khi xử lý button action, hãy giúp người dùng hiểu thao tác có thành công không. Có ba kiểu phản hồi phổ biến:

| Kiểu phản hồi | Dùng khi | Ví dụ |
|---|---|---|
| Cập nhật message gốc bằng `chat.update` | Trạng thái là thông tin chung cả nhóm cần thấy | Thay nút claim bằng dòng “Đang xử lý bởi @minh” |
| Phản hồi ephemeral | Kết quả chỉ dành cho người nhấn | “Bạn đã nhận xử lý incident INC-842.” |
| Gửi message/thread reply | Cần lưu diễn biến trong hội thoại | “Minh đã nhận incident; ETA cập nhật sau 10 phút.” |

Không nên tạo một message mới cho mọi lần click nếu chỉ cần cập nhật trạng thái chung. Có thể cập nhật message gốc để tránh channel có nhiều thông báo lặp. Nếu cần giữ audit trail, ghi sự kiện vào database hoặc gửi một thread reply theo chính sách.

Ví dụ cập nhật message sau khi claim thành công:

```java
methods.chatUpdate(req -> req
    .channel(channelId)
    .ts(messageTs)
    .text("[PRODUCTION] Incident INC-842 đang được xử lý bởi <@U0123456789>."));
```

Đây là ví dụ nội dung text; trong ứng dụng thực tế có thể dựng lại `blocks` để bỏ nút claim hoặc hiển thị trạng thái mới. `chat.update` cần đúng `channel` và `ts`, token có `chat:write` và quyền cập nhật message theo quy định của Slack. Nếu message đã bị xóa hoặc không còn cập nhật được, ghi nhận trạng thái thay vì tự động tạo message mới ngoài ý muốn.

## 10. Nút mở trang nghiệp vụ

Nếu mục tiêu là điều hướng, dùng button có `url` hoặc một link trong section. Trang đích có thể là:

- Incident detail hoặc ticket.
- Dashboard metric, log search hoặc trace.
- Trang deployment/rollback.
- Hồ sơ khách hàng trong CRM có phân quyền.
- Runbook hoặc tài liệu xử lý sự cố.

Ví dụ URL:

```json
{
  "type": "button",
  "text": {"type": "plain_text", "text": "Mở ticket"},
  "url": "https://support.example.com/tickets/TCK-2048"
}
```

### Bảo vệ URL

- Dùng HTTPS và domain thuộc hệ thống được quản lý.
- Không đưa access token, API key, mật khẩu hoặc session cookie vào URL.
- Không dùng URL do người gửi thông báo tùy ý cung cấp nếu chưa kiểm tra allowlist/domain.
- Trang đích phải xác thực người dùng và kiểm tra quyền trên từng bản ghi.
- Dùng ID tham chiếu không nhạy cảm; nếu cần link có thời hạn, tạo token ký ngắn hạn với scope tối thiểu và không dùng nó thay cho kiểm tra quyền ở trang đích.
- Tránh đưa PII hoặc nội dung incident nhạy cảm vào query string vì URL có thể xuất hiện trong browser history, proxy log hoặc referrer.

Nếu cần ghi nhận người dùng đã mở trang, không coi một nút URL đơn thuần là bằng chứng đáng tin cậy rằng họ đã xem hoặc hiểu nội dung. Có thể ghi nhận khi người dùng thực hiện một hành động có xác thực trong trang nghiệp vụ.

## 11. Khi nào cần hộp xác nhận?

Button element hỗ trợ `confirm` để hiển thị hộp thoại xác nhận trước khi gửi hành động. Dùng nó khi thao tác có tác động lớn, khó đảo ngược hoặc có thể gây gián đoạn.

Ví dụ nút hủy triển khai:

```json
{
  "type": "button",
  "action_id": "deployment_cancel",
  "text": {"type": "plain_text", "text": "Hủy triển khai"},
  "style": "danger",
  "value": "DEP-842",
  "confirm": {
    "title": {"type": "plain_text", "text": "Hủy triển khai?"},
    "text": {"type": "mrkdwn", "text": "Thao tác này sẽ dừng deployment đang chạy."},
    "confirm": {"type": "plain_text", "text": "Hủy triển khai"},
    "deny": {"type": "plain_text", "text": "Quay lại"}
  }
}
```

Hộp xác nhận chỉ giảm nhấn nhầm ở giao diện. Backend vẫn phải kiểm tra quyền, trạng thái deployment và điều kiện hủy ngay tại thời điểm nhận action. Không coi việc người dùng nhấn “Confirm” là đủ để bỏ qua authorization hoặc business validation.

Không cần confirmation dialog cho mọi nút. Nút acknowledge đơn giản thường nên thực hiện nhanh; hộp xác nhận liên tục sẽ làm người trực mất thời gian trong lúc xử lý cảnh báo.

## 12. Thiết kế message để không gây nhiễu

Một message tương tác tốt cần làm rõ tình huống, người cần hành động và kết quả của từng nút.

Các nguyên tắc:

- Đặt tiêu đề mô tả sự kiện và mức độ ưu tiên.
- Hiển thị thông tin đủ để quyết định có cần hành động hay không.
- Dùng nhãn động từ cụ thể: “Đã xác nhận”, “Nhận xử lý”, “Mở incident”.
- Không đặt nhiều nút gần nghĩa như “OK”, “Done”, “Resolve” nếu backend xử lý khác nhau.
- Chỉ dùng một nút `primary` cho hành động chính của message; không tô nổi bật mọi lựa chọn.
- Dùng `danger` cho thao tác phá hủy hoặc có rủi ro cao, không dùng chỉ để thu hút chú ý.
- Giới hạn số lựa chọn; nếu quy trình có nhiều bước hoặc nhiều trường, mở trang nghiệp vụ.
- Cập nhật message gốc khi trạng thái thay đổi để người đến sau thấy trạng thái mới.
- Có fallback `text` cấp cao nhất để notification và screen reader có ngữ cảnh.

Ví dụ message có trạng thái sau khi acknowledge:

```text
[PRODUCTION] Cảnh báo thanh toán — INC-842
Đã xác nhận bởi @minh lúc 10:42 UTC.
Người xác nhận đã tiếp nhận cảnh báo; incident vẫn đang mở.
```

Ví dụ trạng thái sau khi claim:

```text
[PRODUCTION] Cảnh báo thanh toán — INC-842
Đang được xử lý bởi @minh.
Trạng thái incident: IN_PROGRESS.
```

Nội dung phải phản ánh đúng dữ liệu backend. Không cập nhật message thành “Đã xử lý” chỉ vì một người nhấn nút acknowledge.

## 13. Lưu trạng thái tương tác trong Java/Spring

Không dùng Slack message làm nguồn dữ liệu chính cho trạng thái nghiệp vụ. Hãy lưu trạng thái acknowledge/claim trong database, sau đó đồng bộ phần hiển thị lên Slack.

Ví dụ schema:

```sql
CREATE TABLE incident_response (
    incident_id       VARCHAR(64) PRIMARY KEY,
    acknowledged_by   VARCHAR(64),
    acknowledged_at   TIMESTAMP,
    claimed_by        VARCHAR(64),
    claimed_at        TIMESTAMP,
    status            VARCHAR(32) NOT NULL,
    slack_team_id     VARCHAR(64),
    slack_channel_id  VARCHAR(64),
    slack_message_ts  VARCHAR(32)
);

CREATE TABLE slack_interaction_log (
    interaction_key  VARCHAR(255) PRIMARY KEY,
    incident_id      VARCHAR(64) NOT NULL,
    slack_user_id    VARCHAR(64) NOT NULL,
    action_id        VARCHAR(128) NOT NULL,
    action_ts        VARCHAR(32),
    result           VARCHAR(32) NOT NULL,
    received_at      TIMESTAMP NOT NULL
);
```

Schema chỉ minh họa. Một incident có thể cần nhiều lần acknowledge theo lịch sử, khi đó dùng bảng event append-only thay vì chỉ lưu một `acknowledged_by`. `slack_message_ts` cần lưu dưới dạng chuỗi để bảo toàn timestamp Slack. Tách workspace và channel giúp tránh nhầm message giữa nhiều installation.

### Service acknowledge idempotent

Ví dụ pseudo-code ở tầng service:

```java
@Transactional
public AcknowledgeResult acknowledge(
        String incidentId,
        String slackUserId) {

    Incident incident = repository.findByIdForUpdate(incidentId)
        .orElseThrow(IncidentNotFoundException::new);

    if (incident.isClosed()) {
        return AcknowledgeResult.closed();
    }

    if (incident.isAcknowledged()) {
        return AcknowledgeResult.alreadyAcknowledged(
            incident.getAcknowledgedBy());
    }

    incident.acknowledge(slackUserId, clock.instant());
    return AcknowledgeResult.acknowledged();
}
```

Phương thức `findByIdForUpdate` và các kiểu kết quả là ví dụ do ứng dụng định nghĩa. Có thể dùng optimistic locking hoặc conditional update thay thế. Cần xác định chính sách nếu nhiều người cùng acknowledge: lưu người đầu tiên, lưu tất cả người xác nhận, hay chỉ lưu một cờ đã xác nhận.

## 14. Bảo mật interaction payload

Button action là request đến từ Slack nhưng dữ liệu bên trong vẫn phải được kiểm tra trước khi thay đổi nghiệp vụ.

- Xác minh chữ ký Slack bằng Signing Secret và kiểm tra timestamp request.
- Chỉ chấp nhận `action_id` đã đăng ký; không thực thi hành động dựa trên chuỗi action tùy ý.
- Lấy Slack user ID từ payload đã xác minh, không lấy danh tính người nhấn từ `value`.
- Xác minh workspace/team và installation tương ứng với dữ liệu incident.
- Kiểm tra người dùng có quyền acknowledge, claim, close hoặc thực hiện thao tác được yêu cầu.
- Xác minh channel và message timestamp thuộc thông báo mà ứng dụng đã tạo.
- Coi `value` là tham chiếu đầu vào; tra cứu trạng thái thật trong database.
- Không đặt secret, token hoặc dữ liệu khách hàng trong `value` hoặc URL button.
- Redact payload và thông tin cá nhân trong log.

Slack signature chứng minh request đến từ Slack và body không bị thay đổi trên đường truyền; nó không tự chứng minh người dùng có quyền nghiệp vụ đối với incident. Authorization vẫn phải thực hiện trong backend.

## 15. Xử lý lỗi và trạng thái cạnh tranh

| Tình huống | Cách phản hồi |
|---|---|
| Incident đã được người khác claim | Không ghi đè owner; trả kết quả cho người nhấn và cập nhật message nếu cần |
| Incident đã đóng | Từ chối claim/ack theo policy và hiển thị trạng thái đã đóng |
| Người nhấn không có quyền | Không thay đổi dữ liệu; trả phản hồi phù hợp, ghi audit event |
| Action được gửi lại | Deduplicate hoặc trả cùng kết quả idempotent |
| Message Slack đã bị xóa | Không giả định action còn hợp lệ; kiểm tra incident và xử lý theo nghiệp vụ |
| `chat.update` thất bại sau khi DB đã cập nhật | Giữ trạng thái nghiệp vụ đã lưu; lên lịch đồng bộ message lại, không rollback claim đã thành công chỉ vì UI lỗi |
| Ack interaction timeout | Kiểm tra command/job đã được ghi bền vững chưa; tránh xử lý lặp |
| URL trang nghiệp vụ hết hạn | Tạo link mới qua trang đã xác thực; không gửi token dài hạn trong URL |

Tách trạng thái nghiệp vụ khỏi trạng thái hiển thị Slack. Nếu DB đã ghi nhận người claim nhưng `chat.update` bị rate limit, incident vẫn thuộc người đó; worker có thể cập nhật message sau khi hết rate limit. Không cho một lỗi giao diện đảo ngược một transaction nghiệp vụ đã thành công.

## 16. Kiểm thử

Kiểm thử phải xác minh hành vi backend, không chỉ việc nút xuất hiện trên Slack:

- Message có fallback text và đúng ba loại lựa chọn theo nghiệp vụ.
- Nút acknowledge ghi đúng incident, Slack user ID và thời điểm.
- Nút claim chỉ gán một owner khi hai người nhấn đồng thời.
- Nhấn lặp cùng action không tạo side effect trùng.
- Người không có quyền không thể claim hoặc đóng incident.
- `value` giả hoặc ID incident không thuộc workspace không làm thay đổi dữ liệu.
- Nút URL mở đúng domain/record; trang đích vẫn yêu cầu đăng nhập và kiểm tra quyền.
- Confirmation dialog được dùng cho thao tác có tác động lớn; backend vẫn kiểm tra trạng thái sau khi xác nhận.
- Request chữ ký sai bị Bolt từ chối; request hợp lệ được handler xử lý.
- Handler acknowledge trong thời hạn Slack yêu cầu; công việc dài chạy qua worker/queue.
- `chat.update` cập nhật đúng message bằng `channel` và `ts` đã lưu.
- Nếu cập nhật Slack thất bại, trạng thái nghiệp vụ vẫn đúng và có cơ chế đồng bộ lại.
- Log không chứa Signing Secret, Bot Token, URL nhạy cảm hoặc payload đầy đủ.

Unit test có thể mock Bolt service và repository để kiểm tra quyền, idempotency và race condition. Integration test dùng workspace/channel sandbox để xác nhận Block Kit render đúng và button action được gửi tới endpoint. Không thử thao tác hủy/đóng hoặc thay đổi dữ liệu production bằng nút test.

## 17. Quy trình chọn loại tương tác

```mermaid
flowchart TD
    A[Chuẩn bị thông báo Slack] --> B{Người nhận cần làm gì?}
    B -->|Chỉ đọc thông tin| C[Gửi message không có nút]
    B -->|Xác nhận đã thấy| D[Nút Đã xác nhận]
    B -->|Nhận trách nhiệm| E[Nút Nhận xử lý]
    B -->|Xem chi tiết| F[Nút Mở trang nghiệp vụ]
    B -->|Thực hiện quy trình nhiều bước| G[Mở workflow hoặc trang nghiệp vụ]
    D --> H[Backend xác minh và ghi trạng thái]
    E --> I[Backend claim nguyên tử và kiểm tra quyền]
    F --> J[Trang đích xác thực và authorize]
    G --> J
    H --> K[Cập nhật trạng thái hiển thị]
    I --> K
```

## 18. Nguyên tắc cần ghi nhớ

Nút “Đã xác nhận” ghi nhận người đã tiếp nhận cảnh báo; nút “Nhận xử lý” gán quyền sở hữu công việc; nút “Mở trang” chỉ điều hướng đến hệ thống nguồn. Ba hành động không thay thế cho nhau. Chỉ thêm button khi có bước tiếp theo rõ ràng; nếu không cần phản hồi, hãy gửi message thông thường.

Với nút tương tác, dùng Block Kit `actions`/`button`, đăng ký `action_id`, bật Interactivity và xử lý payload qua Bolt sau khi xác minh chữ ký. Ack request nhanh, kiểm tra user/workspace/channel/incident ở backend, ghi trạng thái bền vững và xử lý claim nguyên tử để tránh tranh chấp. Với link button, bảo vệ URL và kiểm tra quyền ở trang đích. Cập nhật message Slack sau khi trạng thái nghiệp vụ đã được ghi nhận, không coi việc nhấn nút hoặc việc cập nhật UI là nguồn dữ liệu chính.
