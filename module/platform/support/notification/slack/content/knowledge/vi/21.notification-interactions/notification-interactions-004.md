# Xác nhận tiếp nhận trong thời hạn Slack yêu cầu trước khi xử lý lâu

Slack yêu cầu ứng dụng xác nhận một interaction request trong khoảng 3 giây. Trong khi đó, hành động người dùng kích hoạt có thể cần truy vấn dữ liệu, gọi dịch vụ nghiệp vụ, tạo ticket hoặc gửi thông báo tới nhiều channel. Nếu chờ tất cả công việc hoàn tất rồi mới trả lời Slack, request dễ vượt thời hạn, người dùng thấy lỗi tương tác và backend có thể xử lý cùng một thao tác nhiều lần.

Thiết kế đúng là tách **xác nhận tiếp nhận** khỏi **hoàn tất nghiệp vụ**. Handler xác thực request, kiểm tra điều kiện tối thiểu, lưu công việc vào nguồn bền vững rồi trả ACK ngay. Worker xử lý phần việc dài sau đó và gửi kết quả bằng `response_url`, `chat.update`, `chat.postMessage` hoặc API phù hợp với loại tương tác. ACK chỉ xác nhận ứng dụng đã nhận trách nhiệm xử lý; nó không có nghĩa nghiệp vụ đã hoàn tất.

```mermaid
flowchart TD
    A[Slack interaction request] --> B[Xac thuc signature / envelope]
    B --> C[Parse va validate nhanh]
    C --> D{Can response body ngay?}
    D -->|Options / field errors| E[Tra response Slack yeu cau]
    D -->|Xu ly dai| F[Persist interaction job]
    F --> G{Commit thanh cong?}
    G -->|Khong| H[Khong ACK thanh cong]
    G -->|Co| I[ACK trong 3 giay]
    I --> J[Worker xu ly nghiep vu]
    J --> K[Gui follow-up / cap nhat message]
```

## 1. ACK interaction có ý nghĩa gì?

Khi người dùng bấm button, chọn menu, dùng shortcut hoặc submit modal, Slack gửi interaction payload tới Request URL đã cấu hình. Backend cần phản hồi trong khoảng 3 giây. Với HTTP Interactivity, ACK thường là HTTP 200; tùy loại interaction, response body có thể rỗng hoặc chứa một payload đồng bộ mà Slack yêu cầu. Với Socket Mode, ACK là response gắn đúng `envelope_id` của envelope vừa nhận.

ACK không đồng nghĩa với:

- Công việc nghiệp vụ đã hoàn tất.
- Slack message đã được gửi hoặc cập nhật thành công.
- Người dùng đã được cấp quyền thực hiện thao tác.
- Một side effect bên ngoài đã commit.
- Một message follow-up đã được hiển thị trong channel.

ACK có nghĩa ứng dụng đã tiếp nhận interaction theo giao thức. Vì vậy, chỉ ACK thành công sau khi công việc đã được lưu bền vững hoặc được bàn giao theo cơ chế có xác nhận durability. Nếu chỉ đưa `Runnable` vào executor queue trong bộ nhớ rồi trả 200, tiến trình có thể chết và làm mất công việc sau khi Slack đã được báo nhận.

## 2. Quy tắc thời gian 3 giây

Hãy thiết kế handler với ngân sách nhỏ hơn giới hạn Slack, thay vì nhắm đúng 3 giây. Một mục tiêu vận hành hợp lý là hoàn thành xác thực, parse, persist và ACK trong vài trăm mili giây ở điều kiện bình thường, để còn khoảng đệm cho network, JVM pause và database latency.

Các việc có thể thực hiện trong handler:

- Xác thực Slack signature hoặc kiểm tra Socket Mode envelope.
- Parse payload và xác định loại interaction.
- Kiểm tra action ID, user, workspace và dữ liệu bắt buộc.
- Kiểm tra quyền cơ bản có thể thực hiện nhanh.
- Ghi interaction/inbox và outbox job trong transaction ngắn.
- Trả đúng ACK hoặc response body mà loại interaction yêu cầu.

Các việc nên chuyển sang worker:

- Gọi API nghiệp vụ chậm hoặc nhiều dịch vụ liên tiếp.
- Chạy báo cáo, truy vấn tổng hợp hoặc xử lý file.
- Tạo/cập nhật ticket, chạy workflow hoặc chờ phê duyệt.
- Gửi nhiều Slack message, upload file hoặc retry khi gặp rate limit.
- Chờ một executor có thể đã đầy hoặc chờ một hệ thống đang mất kết nối.

Đặt timeout cho xác thực, database và publish. Không để request thread chờ vô hạn. Theo dõi riêng thời gian ACK và thời gian xử lý worker để biết vấn đề nằm ở ingress hay nghiệp vụ.

## 3. Phân biệt các loại interaction và response cần trả

Không phải mọi interaction đều có thể ACK bằng một HTTP 200 rỗng. Một số loại cần response body đồng bộ để Slack tiếp tục hiển thị giao diện đúng.

| Loại interaction | ACK/response đồng bộ | Phần việc dài |
|---|---|---|
| `block_actions` | Thường HTTP 200 rỗng để xác nhận đã nhận action | Persist job rồi xử lý; dùng `response_url` hoặc Web API để phản hồi sau |
| `shortcut` | HTTP 200 nhanh; nếu cần mở modal, dùng `trigger_id` ngay | Persist nghiệp vụ sau khi đã thực hiện thao tác UI cần thiết |
| `view_submission` | HTTP 200; có thể kèm `response_action` như `errors`, `update`, `push` hoặc `clear` | Persist công việc; cập nhật view sau bằng Web API nếu modal cần tiếp tục hiển thị |
| `view_closed` | HTTP 200 nhanh | Lưu trạng thái đóng nếu nghiệp vụ cần; không giữ request mở |
| `block_suggestion` / options request | Trả danh sách options trong response body ngay | Chuẩn bị dữ liệu/cache trước; không thể chỉ enqueue rồi trả body rỗng |

Tên loại payload và cấu trúc có thể khác tùy thành phần Slack. Handler phải dispatch theo `type` và validate các trường tương ứng. Nếu loại request yêu cầu một response body cụ thể, không được thay bằng ACK rỗng chỉ vì muốn xử lý bất đồng bộ.

## 4. `block_actions`: ACK nhanh, xử lý hành động phía sau

Với button hoặc select trong Block Kit, Slack gửi `block_actions` payload. Handler cần xác thực request, lấy user/action/message context, kiểm tra điều kiện cơ bản rồi persist công việc. Sau khi commit, trả HTTP 200 rỗng. Worker tiếp tục claim incident, tạo ticket hoặc chạy hành động dài.

Ví dụ một nút “Nhận xử lý”:

```java
@PostMapping(
    path = "/slack/interactions",
    consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
)
public ResponseEntity<Void> handleBlockAction(
    @RequestBody String rawBody,
    @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
    @RequestHeader("X-Slack-Signature") String signature
) {
    if (!signatureVerifier.verify(rawBody, timestamp, signature)) {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
    }

    SlackInteractionPayload payload = parser.parseFormPayload(rawBody);
    validateBlockAction(payload);
    interactionIngress.persist(payload);

    return ResponseEntity.ok().build();
}
```

Đây là cấu trúc minh họa. `persist` phải trả về sau khi transaction commit. `parseFormPayload` cần lấy trường `payload` từ form body và URL-decode đúng cách; chữ ký phải được kiểm tra trên raw body trước khi parse. Không gọi `chat.postMessage` hoặc dịch vụ nghiệp vụ dài trong controller.

Sau ACK, worker có thể POST tới `response_url` nếu payload có URL này và URL còn hiệu lực, hoặc dùng `chat.update` với `channel`/`ts` đã lưu để thay message gốc. Nếu chỉ cần báo cho người bấm một kết quả riêng, chọn ephemeral response phù hợp. Không giả định mọi interaction payload đều có `response_url`.

## 5. `view_submission`: ACK và xử lý lỗi form đúng cách

Khi người dùng submit modal, Slack gửi `view_submission`. Nếu dữ liệu form không hợp lệ và cần hiển thị lỗi tại field, phải trả response body đồng bộ với `response_action: "errors"` trong thời hạn ACK. Không enqueue một lỗi validation rồi để worker trả sau; khi đó modal có thể đã đóng hoặc người dùng không thấy field nào cần sửa.

Ví dụ response lỗi field:

```json
{
  "response_action": "errors",
  "errors": {
    "incident_summary": "Vui lòng nhập nội dung tóm tắt."
  }
}
```

Nếu dữ liệu hợp lệ nhưng công việc phía sau kéo dài, persist job trước khi ACK. Quyết định UI cần được thiết kế rõ:

- Nếu có thể đóng modal sau khi tiếp nhận, ACK theo response phù hợp để hoàn tất submission rồi gửi kết quả sau qua message/notification.
- Nếu muốn giữ người dùng trong luồng modal, có thể ACK bằng `response_action: "update"` với một view trạng thái “Đang xử lý”, sau đó worker dùng `views.update` để cập nhật view khi có kết quả.
- Nếu muốn đẩy sang một bước modal khác ngay lập tức, dùng `response_action: "push"` theo đúng schema và giới hạn của Slack.

Không để người dùng chờ request mở trong khi backend chạy nghiệp vụ. Khi worker cần cập nhật modal sau ACK, lưu `view.id`, `view.hash` hoặc context cần thiết từ payload và dùng Slack Web API theo quyền được cấp. Kiểm tra hash/version để tránh ghi đè view đã thay đổi bởi một thao tác mới hơn.

## 6. `block_suggestion`: trường hợp cần trả dữ liệu ngay

External select hoặc thành phần gợi ý động có thể tạo `block_suggestion` request. Slack cần danh sách options trong response body để hiển thị cho người dùng. Đây là một trường hợp không thể đơn giản ACK rỗng rồi để worker gửi kết quả sau.

Để đáp ứng thời hạn:

- Chuẩn bị dữ liệu gợi ý trong cache hoặc index cập nhật nền.
- Giới hạn kích thước truy vấn và số options trả về.
- Dùng tìm kiếm nhanh trên dữ liệu cục bộ đã đồng bộ.
- Nếu nguồn dữ liệu chậm, trả kết quả phù hợp theo policy hoặc danh sách rỗng; không giữ request quá hạn.
- Theo dõi latency riêng cho options request.

Không gọi nhiều dịch vụ bên ngoài tuần tự trong request options. Nếu cần dữ liệu mới, đồng bộ trước bằng job nền và để handler chỉ truy vấn cache/index nhanh. Kiểm tra cấu trúc response options theo loại select đang dùng.

## 7. Shortcut và `trigger_id` có thời hạn ngắn

Global shortcut hoặc message shortcut thường cung cấp `trigger_id`. Nếu tương tác cần mở modal bằng `views.open`, `trigger_id` phải được dùng rất sớm và chỉ có thời hạn ngắn, khoảng 3 giây; nó cũng chỉ dùng được một lần. Vì vậy, không đưa riêng `trigger_id` vào hàng đợi để worker mở modal sau vài giây hoặc vài phút.

Luồng phù hợp:

1. Xác thực interaction payload.
2. Kiểm tra quyền và lấy dữ liệu tối thiểu cần cho modal.
3. Gọi `views.open` ngay trong ngân sách 3 giây nếu đây là hành động UI bắt buộc.
4. Persist công việc dài hoặc context cần xử lý sau khi đã mở modal thành công.
5. ACK interaction đúng hạn.

Nếu `views.open` phụ thuộc một truy vấn chậm, hãy thiết kế modal ban đầu nhẹ, dùng dữ liệu có sẵn hoặc mở view trạng thái trước. Không chờ worker bất đồng bộ sử dụng một `trigger_id` đã hết hạn. `trigger_id` không phải credential lâu dài và không được lưu làm cách tiếp tục workflow sau này.

## 8. Xác thực HTTP interaction trước khi ACK

Với HTTP Interactivity, Slack gửi request có `X-Slack-Request-Timestamp` và `X-Slack-Signature`. Backend phải xác thực chữ ký trên raw request body trước khi tin payload hoặc enqueue công việc.

Quy trình cơ bản:

1. Đọc raw body nguyên vẹn.
2. Lấy hai header chữ ký và timestamp.
3. Tạo base string `v0:{timestamp}:{rawBody}`.
4. Tính HMAC-SHA256 bằng Signing Secret của Slack app.
5. So sánh chữ ký bằng constant-time comparison.
6. Từ chối timestamp quá cũ theo cửa sổ chống replay, thường khoảng 5 phút.
7. Chỉ sau khi hợp lệ mới parse form field `payload` và kiểm tra user/action.

Không parse JSON rồi serialize lại trước khi tính signature vì byte body sẽ thay đổi. Không dùng legacy `token` trong payload làm cơ chế xác thực chính. Không ghi Signing Secret, chữ ký hoặc raw payload nhạy cảm vào log.

Với Socket Mode, không dùng HTTP signature verifier cho envelope. Xác thực kết nối bằng App-Level Token và xử lý message theo protocol/SDK. Trong cả hai transport, chỉ ACK sau khi công việc đã được persist theo thiết kế.

## 9. ACK Socket Mode đúng envelope

Trong Socket Mode, Slack gửi envelope qua WebSocket. Ứng dụng phải gửi ACK có đúng `envelope_id` trong thời hạn yêu cầu. Nếu envelope chứa interaction payload, handler parse loại tương tác, persist công việc rồi ACK envelope. Worker xử lý nghiệp vụ sau đó.

Ví dụ envelope response tối thiểu:

```json
{
  "envelope_id": "envelope-123"
}
```

Không dùng `action_id`, `trigger_id` hoặc `event_id` thay cho `envelope_id`. Nếu envelope cho phép response payload theo protocol, chỉ gửi payload đồng bộ khi loại tương tác cần; còn phần nghiệp vụ dài vẫn chạy ở worker.

Ví dụ cấu trúc listener:

```java
public void onInteractionEnvelope(SocketEnvelope envelope) {
    SlackInteractionPayload payload = parser.parse(envelope.payload());
    interactionIngress.persist(payload);
    socketModeClient.ack(envelope.envelopeId());
}
```

`SocketEnvelope`, `SocketModeClient` và `ack` là abstraction minh họa; API cụ thể phụ thuộc phiên bản Slack Java SDK. Không ACK trước khi `persist` thành công. Không thực hiện nghiệp vụ dài trong callback WebSocket vì callback bị chặn có thể làm chậm các envelope tiếp theo.

## 10. Persist trước ACK bằng inbox/outbox

Để tránh mất interaction khi tiến trình restart, lưu công việc vào database hoặc broker bền vững trước khi trả ACK. Một mẫu dễ kiểm soát là transactional inbox/outbox:

- Inbox lưu interaction đã xác thực và trạng thái tiếp nhận.
- Outbox lưu job cần worker thực hiện.
- Hai bản ghi được commit trong cùng transaction.
- Controller ACK sau khi transaction hoàn tất.
- Publisher nền chuyển outbox sang broker; worker xử lý job.

Ví dụ bảng inbox có thể gồm `interaction_id`, `workspace_id`, `user_id`, `action_id`, `business_key`, `received_at`, `payload_ref`, `status`. Outbox có `job_id`, `interaction_id`, `job_type`, `created_at`, `published_at` và attempt metadata.

Không cần lưu toàn bộ payload nếu worker chỉ cần một số trường. Nếu cần giữ raw payload, mã hóa hoặc lưu trong kho có phân quyền và đặt retention. Không lưu token, Signing Secret hoặc URL capability trong job.

Nếu publish broker trực tiếp, chỉ ACK sau publisher confirm theo durability policy của broker. Việc gọi một hàm async `send()` rồi lập tức trả 200 không chứng minh broker đã nhận message bền vững.

## 11. Spring service: transaction phải commit trước khi controller ACK

Tách ingress persistence thành bean Spring riêng để `@Transactional` được áp dụng qua proxy. Controller chỉ tiếp tục trả ACK sau khi lời gọi transaction hoàn tất.

```java
@Service
public class SlackInteractionIngress {
    private final InteractionRepository interactions;
    private final InteractionOutboxRepository outbox;

    public SlackInteractionIngress(
        InteractionRepository interactions,
        InteractionOutboxRepository outbox
    ) {
        this.interactions = interactions;
        this.outbox = outbox;
    }

    @Transactional
    public void persist(InteractionCommand command) {
        boolean inserted = interactions.insertIfAbsent(command);
        if (!inserted) {
            return;
        }
        outbox.append(command.interactionId(), command.jobType());
    }
}
```

`insertIfAbsent` cần dựa trên unique constraint hoặc thao tác upsert nguyên tử. Không chỉ gọi `existsById` rồi `save`, vì hai request đồng thời có thể cùng thấy chưa tồn tại. Nếu interaction đã được persist từ lần trước, có thể ACK lần trùng mà không tạo job mới.

Không bắt exception commit rồi bỏ qua để trả HTTP 200. Nếu database rollback hoặc outbox insert thất bại, lời gọi `persist` phải báo lỗi ra controller. Chỉ ACK khi transaction đã commit; nếu không, Slack được báo nhận trong khi công việc có thể đã mất.

## 12. Controller phân nhánh theo loại interaction

Controller cần tách response đồng bộ khỏi job bất đồng bộ. Ví dụ pseudo-code:

```java
public ResponseEntity<?> receive(SlackInteractionPayload payload) {
    return switch (payload.type()) {
        case "block_actions" -> {
            validateAction(payload);
            ingress.persist(InteractionCommand.from(payload));
            yield ResponseEntity.ok().build();
        }
        case "view_submission" -> {
            Map<String, String> errors = validateViewFields(payload);
            if (!errors.isEmpty()) {
                yield ResponseEntity.ok(viewErrors(errors));
            }
            ingress.persist(InteractionCommand.from(payload));
            yield ResponseEntity.ok().build();
        }
        case "block_suggestion" ->
            ResponseEntity.ok(optionsService.findFast(payload));
        default -> ResponseEntity.badRequest().build();
    };
}
```

Đây là cấu trúc minh họa, giả định signature đã được xác minh trước khi gọi. `viewErrors` phải tạo đúng schema Slack yêu cầu. Nếu `view_submission` cần cập nhật modal trạng thái chờ, controller có thể trả response action tương ứng thay cho body rỗng. `block_suggestion` phải trả options ngay; không đưa nhánh này vào queue rồi ACK rỗng.

Không trả HTTP 200 cho loại payload không được hỗ trợ mà không ghi nhận. Nếu Slack gửi loại interaction mới sau khi app được cập nhật, log mã loại đã lọc và xử lý theo policy thay vì âm thầm bỏ qua.

## 13. Idempotency khi Slack gửi lại hoặc người dùng bấm nhiều lần

Một interaction có thể được gửi lặp do network hoặc người dùng bấm button nhiều lần. Việc ACK nhanh không loại bỏ yêu cầu idempotency.

Tạo khóa xử lý ổn định từ ngữ cảnh nghiệp vụ và action. Ví dụ với block action có thể kết hợp workspace/team, user, message timestamp, `action_ts`, action ID và business key. Với modal submission, có thể dùng view ID, callback ID, user và một operation ID do ứng dụng đặt trong `private_metadata` hoặc dữ liệu form. Không dùng `trigger_id` làm khóa lâu dài.

Đặt unique constraint trên interaction/operation key. Khi request trùng:

- Không chạy lại side effect nghiệp vụ.
- Nếu lần trước đã persist thành công, trả ACK đúng hạn.
- Nếu lần trước đang xử lý, giữ nguyên một job và để worker tiếp tục.
- Nếu kết quả trước chưa xác định, đối soát trước khi thực hiện lại.

Với hành động như “claim incident”, cập nhật trạng thái bằng transaction hoặc compare-and-set để chỉ một người claim thành công. Các lần bấm sau có thể nhận phản hồi cho biết incident đã được nhận bởi ai.

## 14. Worker thực hiện nghiệp vụ và gửi kết quả sau ACK

Worker nhận job từ outbox/broker và thực hiện phần việc dài. Tách các side effect thành bước có trạng thái để retry một bước không lặp lại bước đã hoàn tất.

Ví dụ state machine:

```text
RECEIVED
  -> VALIDATED
  -> BUSINESS_ACTION_PENDING
  -> BUSINESS_ACTION_DONE
  -> SLACK_RESPONSE_PENDING
  -> COMPLETED

Lỗi tạm thời -> RETRY_WAIT
Lỗi không thể tự phục hồi -> DEAD_LETTERED
Kết quả side effect chưa rõ -> UNKNOWN
```

Nếu tạo ticket thành công nhưng gửi Slack thất bại, worker chỉ retry bước gửi Slack, không tạo ticket thứ hai. Nếu gọi `chat.postMessage` timeout sau khi Slack có thể đã tạo message, lưu `UNKNOWN` và đối soát trước khi gửi lại. Không coi mọi exception là bằng chứng side effect chưa xảy ra.

Worker nên có timeout cho I/O, concurrency hữu hạn, rate limiter, backoff có jitter và dead-letter policy. Khi Slack trả HTTP 429, đọc `Retry-After` rồi lên lịch retry; không giữ thread bằng `Thread.sleep`.

## 15. Phản hồi cho người dùng sau khi ACK

Sau khi đã ACK, ứng dụng vẫn có thể thông báo kết quả bằng cơ chế phù hợp:

| Mục tiêu | Cách phản hồi |
|---|---|
| Thông báo riêng cho người bấm | POST `response_url` với `response_type: "ephemeral"` nếu payload có URL và URL còn hạn |
| Thông báo cho cả channel | `response_url` với `in_channel` hoặc `chat.postMessage` tới channel đã xác minh |
| Thay message/button thành trạng thái mới | `response_url` với `replace_original`, hoặc `chat.update` bằng channel và `ts` đã lưu |
| Ghi diễn biến vào thread | `chat.postMessage` với `thread_ts` là timestamp message gốc |
| Cập nhật modal đang mở | Slack Web API như `views.update` với view reference hợp lệ |

`response_url` có thời hạn và giới hạn số lần sử dụng; không dùng làm kênh cập nhật vô hạn. Nếu công việc có thể kéo dài quá thời hạn URL, lưu message reference và dùng Web API với token phù hợp. Không trả URL về browser hoặc ghi URL vào log.

ACK ban đầu và follow-up là hai thao tác độc lập. Nếu ACK thành công nhưng follow-up thất bại, không yêu cầu Slack gửi lại interaction; worker xử lý retry follow-up theo delivery state nội bộ.

## 16. Khi durable storage hoặc queue gặp sự cố

Nếu không thể persist công việc, ứng dụng chưa thể đảm bảo sẽ xử lý sau ACK. Không trả ACK thành công chỉ vì đã nhận payload vào một biến hoặc in-memory executor.

| Tình huống | Hành động |
|---|---|
| Database commit thành công | ACK; worker xử lý từ outbox |
| Broker publish confirm thành công | ACK; consumer xử lý message bền vững |
| Database/broker không ghi được | Không ACK thành công; trả lỗi phù hợp và ghi nhận sự cố tiếp nhận |
| Persist thành công nhưng ACK bị mất | Request có thể tới lại; dedup ngăn tạo job thứ hai |
| Worker dừng sau ACK | Job còn trong durable queue/outbox và được xử lý khi phục hồi |
| Executor đầy nhưng outbox còn dữ liệu | Không mất job; scheduler có thể submit lại sau |
| Tất cả storage quá tải | Từ chối tiếp nhận theo policy; không xác nhận một công việc chưa lưu |

Với HTTP interaction, nếu không thể persist trước deadline, không giả vờ đã nhận thành công. Trả lỗi hoặc để request thất bại theo cơ chế transport; không nên dựa vào giả định Slack sẽ luôn redeliver interaction như Events API. Có thể cần hướng dẫn người dùng thử lại thao tác và cung cấp trạng thái rõ trong giao diện ứng dụng.

Với Socket Mode, không gửi envelope ACK nếu chưa lưu bền vững. Theo dõi reconnect và hành vi retry của SDK/protocol, nhưng vẫn thiết kế dedup vì trạng thái kết nối có thể không rõ sau lỗi mạng.

## 17. Phân biệt ACK interaction với ACK Events API

Cả interaction request và Events API callback đều có yêu cầu phản hồi nhanh, nhưng loại payload, mục đích và response body khác nhau. Không dùng cùng một parser hoặc response strategy cho mọi endpoint chỉ vì đều nhận request từ Slack.

| Nội dung | Interactivity | Events API |
|---|---|---|
| Ví dụ | Button, select, shortcut, modal submission | Message event, reaction event, member event |
| HTTP ACK | HTTP 200 trong khoảng 3 giây | HTTP 2xx trong khoảng 3 giây |
| Response body | Có thể cần errors/options/response_action | Thường ACK đơn giản; URL verification có challenge riêng |
| Định danh | Action/view/message context; tạo idempotency key phù hợp | `event_id` của event callback |
| Follow-up | `response_url`, `chat.update`, `views.update` hoặc `chat.postMessage` | Worker thực hiện nghiệp vụ và Web API follow-up |
| Signature | Slack request signature trên raw body | Slack request signature trên raw body |

Tách endpoint hoặc ít nhất tách handler theo payload type. Một interaction `block_suggestion` cần options response; một Events API `event_callback` cần persist event rồi ACK. Dùng chung infrastructure xác thực/persistence được, nhưng không dùng chung logic response một cách mù quáng.

## 18. Observability: đo ACK và thời gian xử lý riêng

Để biết hệ thống có đáp ứng Slack deadline hay không, cần metric riêng cho ingress và worker.

Các metric nên theo dõi:

- `slack_interaction_ack_latency`: thời gian từ lúc nhận request tới lúc ACK.
- `slack_interaction_ack_deadline_miss_total`: số request vượt thời hạn.
- `slack_interaction_signature_failures_total`: số request signature không hợp lệ.
- `slack_interaction_persist_failures_total`: số lỗi database/outbox/broker trước ACK.
- `slack_interaction_duplicate_total`: số request trùng được deduplicate.
- Queue depth và tuổi job cũ nhất.
- `slack_interaction_worker_duration`: thời gian xử lý nghiệp vụ sau ACK.
- Tỷ lệ retry, DLQ và kết quả `UNKNOWN`.
- Tỷ lệ follow-up `response_url`/Web API thành công, lỗi và timeout.

Đặt cảnh báo khi p95/p99 ACK latency tiến gần deadline, không chỉ khi đã vượt 3 giây. Theo dõi queue age để phát hiện handler ACK nhanh nhưng worker không xử lý kịp.

Log có thể chứa interaction ID nội bộ, action ID, workspace key, user ID đã được kiểm soát, business key, queue job ID, ACK status và error class. Không ghi Signing Secret, raw payload nhạy cảm, `response_url`, bot token hoặc App-Level Token. Không đưa user ID, message text hay interaction ID có cardinality cao vào metric label.

## 19. Kiểm thử ACK trước xử lý dài

Kiểm thử cần chứng minh thời gian ACK không phụ thuộc thời gian worker hoàn tất.

**Controller test:**

- Signature hợp lệ, persist thành công thì trả ACK đúng response.
- Signature sai bị từ chối và không tạo job.
- Controller không gọi business handler dài.
- `view_submission` lỗi field trả `response_action: errors` đồng bộ.
- `block_suggestion` trả options body thay vì ACK rỗng.
- Shortcut mở modal dùng `trigger_id` trong thời hạn ngắn.

**Persistence test:**

- Inbox và outbox được ghi trong cùng transaction.
- Commit thất bại thì không ACK thành công.
- Unique constraint ngăn request trùng tạo job thứ hai.
- ACK chỉ xảy ra sau khi transaction commit.

**Worker test:**

- Worker xử lý sau khi controller đã trả ACK.
- Worker restart không làm mất job chưa hoàn tất.
- Side effect đã hoàn tất không bị lặp khi retry bước tiếp theo.
- HTTP 429 tuân thủ `Retry-After`.
- Timeout sau khi có thể đã gửi message chuyển `UNKNOWN` để đối soát.

**Socket Mode test:**

- ACK chứa đúng `envelope_id`.
- Persist trước ACK.
- Callback không chạy nghiệp vụ dài.
- Lỗi persistence không tạo ACK thành công.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Worker mất 30 giây xử lý | Handler vẫn ACK ngay sau persist |
| Database commit lỗi | Không ACK thành công |
| ACK bị mất sau commit | Request lặp được deduplicate |
| Người dùng bấm button hai lần | Chỉ một side effect nghiệp vụ |
| Modal có lỗi field | Trả lỗi field trong response đồng bộ |
| Options request | Trả danh sách options trong deadline |
| `trigger_id` sắp hết hạn | Mở modal ngay hoặc không dùng trigger đã hết hạn |
| Socket envelope được lưu | ACK đúng `envelope_id` sau persist |
| Worker gặp 429 | Retry sau `Retry-After`, ingress không bị giữ |

## 20. Ví dụ tổng hợp: nhận yêu cầu claim incident

Một bot gửi Block Kit message cho incident `INC-2081` với button `acknowledge_incident`. Khi kỹ sư bấm nút, Slack gửi `block_actions` tới endpoint Spring. Controller đọc raw body, xác thực `X-Slack-Signature` và timestamp, parse user/action/message context rồi kiểm tra nhanh action ID có được hỗ trợ hay không.

Ingress service ghi interaction vào inbox và tạo outbox job trong cùng transaction. Unique key gắn với incident và thao tác claim ngăn một lần bấm lặp tạo nhiều job. Database commit hoàn tất, controller trả HTTP 200 trong thời hạn Slack yêu cầu. Tại thời điểm này, hệ thống mới xác nhận đã nhận yêu cầu; chưa tuyên bố incident đã được claim.

Worker lấy job, kiểm tra trạng thái incident và thực hiện claim bằng transaction/compare-and-set. Nếu người bấm là người đầu tiên claim thành công, worker cập nhật incident owner và dùng `chat.update` hoặc `response_url` còn hiệu lực để thay message thành `ACKNOWLEDGED`. Nếu người khác đã claim trước, worker gửi phản hồi phù hợp cho người bấm và không ghi đè owner.

Nếu bước claim cần gọi dịch vụ nội bộ mất 20 giây, interaction vẫn đã được ACK sau khi persist. Nếu Slack API trả 429 khi cập nhật message, worker lên lịch retry theo `Retry-After`; request ban đầu không bị giữ mở. Nếu worker dừng sau khi claim nhưng trước khi cập nhật Slack message, job còn trạng thái để tiếp tục chỉ bước notification, không claim incident lần nữa.

Nếu database không thể commit, controller không trả ACK thành công. Nếu commit thành công nhưng response HTTP bị mất, lần request lặp được nhận diện bằng idempotency key và không tạo claim thứ hai. Thiết kế này bảo đảm Slack nhận được xác nhận đúng hạn, còn phần xử lý dài có thể retry và phục hồi độc lập.

Quy tắc cốt lõi là xác thực, persist và ACK nhanh; mọi việc có thể kéo dài được chuyển sang worker. Những loại interaction cần response body đồng bộ như field errors hoặc dynamic options vẫn phải được trả đúng schema ngay trong deadline. Với ranh giới rõ ràng này, ứng dụng Java/Spring có thể đáp ứng yêu cầu thời gian của Slack mà vẫn giữ được độ tin cậy, khả năng retry và tính nhất quán của nghiệp vụ.
