# Phân biệt acknowledgment kỹ thuật với xác nhận nghiệp vụ

## Một lần nhấn button có hai loại xác nhận khác nhau

Khi người dùng nhấn button trong Slack, Slack gửi một interaction request tới Request URL của ứng dụng. Backend Java/Spring cần phản hồi nhanh để Slack biết request đã được tiếp nhận. Tuy nhiên, việc backend trả HTTP `200 OK` chỉ xác nhận tầng giao tiếp; nó không tự chứng minh thao tác nghiệp vụ đã hoàn tất.

Ví dụ, người trực nhấn button **“Nhận xử lý”** trên cảnh báo ticket. Có hai việc riêng biệt:

1. **Acknowledgment kỹ thuật:** backend đã nhận và xác minh interaction request, sau đó trả lời Slack trong thời hạn yêu cầu.
2. **Xác nhận nghiệp vụ:** hệ thống hỗ trợ đã kiểm tra quyền, kiểm tra trạng thái ticket và ghi nhận người trực là người tiếp nhận ticket.

Nếu backend trả HTTP `200` ngay sau khi nhận request nhưng worker nền chưa cập nhật ticket, Slack đã nhận được acknowledgment kỹ thuật. Ticket vẫn có thể đang ở trạng thái `OPEN` hoặc `UNASSIGNED`. Chỉ sau khi giao dịch nghiệp vụ commit thành công mới được thông báo rằng ticket đã được tiếp nhận.

```mermaid
sequenceDiagram
    actor U as Người trực
    participant S as Slack
    participant A as Spring Interaction API
    participant Q as Outbox/Queue
    participant B as Business Service
    participant DB as Database

    U->>S: Nhấn “Nhận xử lý”
    S->>A: block_actions request
    A->>A: Xác minh chữ ký và payload
    A->>Q: Lưu interaction command bền vững
    Q-->>A: Đã lưu
    A-->>S: HTTP 200 (technical acknowledgment)
    S-->>U: Slack xác nhận đã nhận thao tác
    Q->>B: Xử lý command
    B->>DB: Kiểm tra quyền và cập nhật ticket
    DB-->>B: Commit thành công
    B->>S: Cập nhật message / phản hồi kết quả
    S-->>U: “Đã nhận xử lý bởi …”
```

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, sự phân biệt này giúp người dùng không nhầm việc Slack nhận được click với việc ticket đã đổi trạng thái. UI nên thể hiện đúng giai đoạn: đã nhận yêu cầu, đang xử lý, thành công hoặc bị từ chối.

## Acknowledgment kỹ thuật là gì?

Khi Slack gửi một interactive request như `block_actions`, ứng dụng cần phản hồi trong khoảng thời gian ngắn, thông thường **3 giây**. Nếu backend không phản hồi đúng hạn, Slack có thể hiển thị lỗi tương tác hoặc thông báo rằng ứng dụng không phản hồi.

Trong endpoint tự triển khai bằng Spring, acknowledgment kỹ thuật thường là HTTP response thành công, ví dụ HTTP `200 OK`. Với Slack Bolt, handler gọi `ack()` để gửi acknowledgment. Đây là phản hồi giao thức cho Slack, không phải bằng chứng về kết quả nghiệp vụ.

Một acknowledgment kỹ thuật có các đặc điểm:

- Xác nhận request đã được backend tiếp nhận và xử lý ở mức giao thức.
- Được gửi trong SLA tương tác của Slack.
- Không có nghĩa ticket đã được gán, incident đã được đóng hoặc deployment đã được phê duyệt.
- Không thay thế việc kiểm tra quyền, trạng thái và điều kiện nghiệp vụ.
- Không nên được gửi trước khi backend đã có khả năng chịu trách nhiệm tiếp tục xử lý request.

Với tác vụ rất ngắn, backend có thể xử lý nghiệp vụ rồi trả HTTP 200 nếu chắc chắn hoàn tất trong thời hạn. Với tác vụ có thể mất thời gian, nên xác minh request, lưu command vào outbox/queue bền vững rồi trả HTTP 200; worker xử lý phần nghiệp vụ sau đó.

### HTTP 200 không đồng nghĩa với thành công nghiệp vụ

HTTP `200` cho biết endpoint đã trả response thành công ở tầng HTTP. Nó không nói rằng:

- Người nhấn có quyền nhận ticket.
- Ticket vẫn đang mở và chưa được người khác nhận.
- Database đã commit thay đổi nghiệp vụ.
- Hệ thống ngoài đã hoàn tất hành động.
- Slack message đã được cập nhật với trạng thái cuối cùng.

Không dùng nội dung “Đã nhận xử lý” ngay trong response acknowledgment nếu backend mới chỉ lưu command chờ xử lý. Có thể phản hồi một câu trung tính như “Đã nhận yêu cầu, đang xử lý” nếu thiết kế interaction cần hiển thị feedback ngay; kết quả cuối cùng phải được gửi sau khi business service xác nhận.

## Xác nhận nghiệp vụ là gì?

Xác nhận nghiệp vụ là kết quả do hệ thống nguồn ghi nhận sau khi áp dụng các quy tắc domain. Nó trả lời câu hỏi: “Thao tác mà người dùng yêu cầu đã thực sự xảy ra chưa?”

Với button `ticket_acknowledge`, xác nhận nghiệp vụ có thể gồm:

1. Định danh người nhấn từ Slack user ID và ánh xạ tới tài khoản nội bộ đã xác thực.
2. Xác minh workspace và ticket thuộc đúng tenant/phạm vi.
3. Kiểm tra người dùng có quyền tiếp nhận ticket hay không.
4. Đọc trạng thái hiện tại và xác minh ticket còn cho phép chuyển sang `ACKNOWLEDGED` hoặc `ASSIGNED`.
5. Thực hiện chuyển trạng thái trong transaction database.
6. Ghi actor, thời điểm, trạng thái trước/sau và kết quả vào audit log.
7. Sau commit, cập nhật Slack message để người nhận thấy kết quả thực tế.

Nếu ticket đã được người khác nhận trước đó, backend có thể từ chối lệnh hoặc trả kết quả idempotent theo chính sách. Dù kết quả là từ chối, request vẫn có thể đã được acknowledgment kỹ thuật thành công; hai kết quả không mâu thuẫn.

### Ví dụ trạng thái nên phân biệt

| Trạng thái | Ý nghĩa | Ai xác nhận? |
|---|---|---|
| `RECEIVED` | Endpoint đã nhận request và xác minh được chữ ký/payload | Interaction API |
| `QUEUED` | Command đã được lưu bền vững để xử lý sau | Outbox/queue |
| `PROCESSING` | Worker đang kiểm tra và thực hiện nghiệp vụ | Business worker |
| `SUCCEEDED` | Thay đổi nghiệp vụ đã commit thành công | Hệ thống nguồn |
| `REJECTED` | Lệnh hợp lệ về giao thức nhưng không được nghiệp vụ cho phép | Hệ thống nguồn |
| `FAILED` | Xử lý nghiệp vụ gặp lỗi và không hoàn tất | Hệ thống nguồn |
| `UNKNOWN` | Không xác định được transaction hoặc side effect đã hoàn tất hay chưa | Reconciliation process |

Không nhất thiết phải lưu tất cả các trạng thái trong mọi ứng dụng, nhưng cần có cách phân biệt request đã nhận với hành động nghiệp vụ đã hoàn tất. Đặc biệt, không chuyển `QUEUED` thành `SUCCEEDED` chỉ vì đã trả HTTP 200 cho Slack.

## Vì sao phải acknowledgment nhanh nhưng xử lý nghiệp vụ có thể chậm

Slack yêu cầu endpoint phản hồi nhanh để giao diện tương tác không bị treo. Trong khi đó, nghiệp vụ có thể cần gọi database, kiểm tra nhiều dịch vụ, xác minh quyền, cập nhật ticket và ghi audit. Nếu cố thực hiện tất cả đồng bộ trong request Slack, backend có thể vượt thời hạn phản hồi.

Một mẫu triển khai phù hợp là:

1. Đọc raw request body và xác minh chữ ký Slack.
2. Parse payload sau khi xác minh; kiểm tra `type`, `team`, `user` và `actions` cần thiết.
3. Tạo command nội bộ với ID ổn định và thông tin tham chiếu tối thiểu.
4. Lưu command vào transactional outbox hoặc hàng đợi bền vững.
5. Chỉ sau khi lưu thành công, trả HTTP 200 cho Slack.
6. Worker lấy command, kiểm tra quyền và trạng thái hiện tại rồi thực hiện nghiệp vụ.
7. Sau khi có kết quả cuối cùng, cập nhật message hoặc gửi phản hồi phù hợp.

Không trả HTTP 200 rồi mới cố gắng lưu command vào một queue không bền vững nếu mất command sẽ làm mất thao tác của người dùng. Nếu enqueue thất bại trước acknowledgment, trả lỗi phù hợp và ghi nhận để có thể điều tra; đừng xác nhận đã tiếp nhận khi ứng dụng chưa có nơi lưu request.

### Xác minh chữ ký trước khi acknowledgment

Interaction request cần được xác minh bằng Signing Secret của Slack app. Backend kiểm tra `X-Slack-Signature` và `X-Slack-Request-Timestamp` trên raw body trước khi tin payload.

Quy trình tổng quát:

- Đọc raw body nguyên vẹn trước khi parse form.
- Kiểm tra timestamp để hạn chế replay.
- Tạo chuỗi ký `v0:{timestamp}:{raw_body}`.
- Tính HMAC-SHA256 bằng Signing Secret.
- So sánh chữ ký bằng constant-time comparison.
- Chỉ parse `payload` và lưu command sau khi chữ ký hợp lệ.

Request có chữ ký sai không được coi là request hợp lệ và không được đưa vào hàng đợi nghiệp vụ. Có thể trả HTTP `401` hoặc `403` theo quy ước endpoint; không gửi một acknowledgment thành công cho payload không đáng tin cậy.

## Ví dụ endpoint Spring: lưu command rồi trả HTTP 200

Ví dụ dưới đây mô tả ranh giới xử lý. `SlackSignatureVerifier` phải xác minh raw body, còn `SlackPayloadParser` giải mã trường form `payload` sau bước xác minh.

```java
@RestController
@RequestMapping("/integrations/slack")
public class SlackInteractionController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackPayloadParser payloadParser;
    private final InteractionOutbox outbox;

    public SlackInteractionController(
            SlackSignatureVerifier signatureVerifier,
            SlackPayloadParser payloadParser,
            InteractionOutbox outbox) {
        this.signatureVerifier = signatureVerifier;
        this.payloadParser = payloadParser;
        this.outbox = outbox;
    }

    @PostMapping(
        path = "/actions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp) {

        signatureVerifier.verify(rawBody, timestamp, signature);
        SlackInteraction interaction = payloadParser.parse(rawBody);
        InteractionCommand command = InteractionCommand.from(interaction);

        outbox.store(command); // Phải lưu bền vững trước khi acknowledgment.
        return ResponseEntity.ok().build();
    }
}
```

Đây là skeleton minh họa; cần bổ sung xử lý ngoại lệ, giới hạn kích thước body, kiểm tra schema, transaction và metric. `outbox.store` phải commit bền vững trước khi method trả response. Nếu dùng broker, cần xác định rõ thao tác publish có được xác nhận bền vững trước khi trả 200 hay không.

Không để Spring Security CSRF mặc định chặn endpoint trước khi chữ ký Slack được xác minh. Nếu loại route này khỏi CSRF token dành cho trình duyệt, chỉ loại trừ đúng endpoint tích hợp và thay bằng kiểm tra chữ ký Slack; không tắt CSRF toàn ứng dụng.

## Xử lý command và xác nhận nghiệp vụ sau đó

Worker đọc command đã lưu, sau đó gọi service nghiệp vụ. Không tin `value` trong button như một quyết định đã được xác thực; dùng nó làm tham chiếu để tải ticket từ hệ thống nguồn.

Ví dụ command handler:

```java
@Component
public class TicketAcknowledgeHandler {
    private final TicketService ticketService;
    private final SlackMessageUpdater messageUpdater;

    public TicketAcknowledgeHandler(
            TicketService ticketService,
            SlackMessageUpdater messageUpdater) {
        this.ticketService = ticketService;
        this.messageUpdater = messageUpdater;
    }

    public void handle(InteractionCommand command) {
        TicketActionResult result = ticketService.acknowledge(
            command.ticketId(),
            command.workspaceId(),
            command.slackUserId(),
            command.actionId()
        );

        messageUpdater.showResult(command, result);
    }
}
```

`ticketService.acknowledge` phải ánh xạ Slack user ID sang actor nội bộ, kiểm tra quyền và thực hiện state transition trong transaction. `messageUpdater` chỉ chạy sau khi service trả kết quả đã commit hoặc một kết quả nghiệp vụ rõ ràng. Nếu update Slack thất bại, trạng thái ticket vẫn là kết quả có thẩm quyền; worker có thể thử cập nhật UI lại mà không thực hiện lại thao tác nghiệp vụ.

### Cập nhật message sau khi có kết quả

Sau khi nghiệp vụ hoàn tất, ứng dụng có thể:

- Dùng `chat.update` để thay button bằng trạng thái cuối cùng trên message gốc.
- Dùng `response_url` của interaction để gửi phản hồi phù hợp khi payload hỗ trợ và URL còn trong thời hạn.
- Gửi thông báo riêng cho người nhấn nếu kết quả cần được xác nhận cá nhân.

Ví dụ nội dung sau khi commit:

```text
*Ticket SUP-4821 đã được tiếp nhận*
Người phụ trách: @Nguyễn An
Trạng thái: In Progress
```

Nếu nghiệp vụ từ chối vì ticket đã được người khác nhận, nội dung cần nói rõ điều đó, ví dụ “Ticket đã được tiếp nhận bởi người khác”. Không hiển thị “Đã nhận xử lý” chỉ vì button đã được nhấn hoặc endpoint đã trả 200.

## Chống xử lý trùng khi người dùng nhấn nhiều lần

Người dùng có thể nhấn button nhiều lần, Slack có thể gửi lại request trong một số tình huống giao tiếp, hoặc hai worker có thể cùng nhận một command nếu consumer không được thiết kế đúng. Vì vậy, nghiệp vụ phải idempotent.

Một command có thể lưu:

| Trường | Mục đích |
|---|---|
| `interaction_id` | ID nội bộ duy nhất của lần tương tác đã nhận |
| `team_id` | Workspace gửi interaction |
| `user_id` | Slack user đã nhấn |
| `action_id` | Hành động được chọn |
| `value` hoặc `source_id` | ID tham chiếu ticket/incident đã được kiểm tra |
| `message_ts` | Message chứa button |
| `action_ts` | Timestamp của thao tác nếu payload cung cấp |
| `status` | `QUEUED`, `PROCESSING`, `SUCCEEDED`, `REJECTED`, `FAILED` |

Có thể đặt unique constraint theo một khóa tương tác phù hợp, chẳng hạn workspace, message timestamp, action ID, user ID và action timestamp. Tuy nhiên, idempotency nghiệp vụ cần dựa trên quy tắc đối tượng: một ticket chỉ được nhận bởi một actor tại một thời điểm nếu quy trình yêu cầu như vậy.

Ví dụ, cập nhật ticket bằng câu lệnh có điều kiện:

```sql
UPDATE support_ticket
SET assignee_id = :actor_id,
    status = 'IN_PROGRESS',
    acknowledged_at = CURRENT_TIMESTAMP
WHERE ticket_id = :ticket_id
  AND status = 'OPEN'
  AND assignee_id IS NULL;
```

Nếu số dòng cập nhật là `1`, thao tác đã thắng và có thể ghi audit thành công trong cùng transaction. Nếu là `0`, ticket có thể đã được nhận hoặc trạng thái không còn phù hợp; đọc lại trạng thái và trả kết quả nghiệp vụ tương ứng. Không coi lần nhấn thứ hai là thành công mới chỉ vì command đã được nhận kỹ thuật.

## Những tình huống dễ gây nhầm lẫn

| Tình huống | Acknowledgment kỹ thuật | Kết quả nghiệp vụ |
|---|---|---|
| Chữ ký hợp lệ, command lưu thành công, worker đang chờ | Thành công | Chưa hoàn tất; đang `QUEUED` |
| Người nhấn không có quyền nhận ticket | Có thể thành công | `REJECTED` sau khi kiểm tra quyền |
| Ticket đã được người khác nhận | Có thể thành công | Không đổi trạng thái; trả kết quả hiện tại |
| Database/outbox không lưu được command | Chưa nên acknowledgment thành công | Chưa được tiếp nhận bền vững |
| Command đã commit nhưng Slack message update thất bại | Thành công | Nghiệp vụ thành công; chỉ phần hiển thị Slack cần retry |
| Business service timeout sau khi có thể đã commit | Có thể đã acknowledgment | `UNKNOWN`; đối soát database trước khi chạy lại |
| Slack không nhận được HTTP response đúng hạn | Acknowledgment có thể thất bại | Nghiệp vụ có thể vẫn được xử lý nếu command đã lưu; cần idempotency và quan sát |

Điểm cuối rất quan trọng: Slack có thể không nhận được response dù backend đã lưu command. Điều đó không có nghĩa command chưa tồn tại. Nếu Slack hoặc người dùng thử lại, backend phải nhận diện tương tác trùng và không thực hiện hai lần thay đổi nghiệp vụ.

## Phản hồi người dùng mà không nói quá kết quả

Thông điệp UI nên phản ánh đúng trạng thái mà backend biết:

- Sau khi command được lưu: “Đã nhận yêu cầu, đang xử lý”.
- Khi worker bắt đầu: “Đang kiểm tra quyền và trạng thái ticket”.
- Khi transaction commit: “Đã nhận xử lý bởi …”.
- Khi nghiệp vụ từ chối: “Ticket đã được người khác tiếp nhận” hoặc “Bạn không có quyền thực hiện thao tác này”.
- Khi hệ thống chưa xác định được kết quả: “Chưa xác nhận được kết quả; vui lòng kiểm tra ticket trong hệ thống”.

Tránh dùng cùng một nhãn “Success” cho HTTP acknowledgment, enqueue và business commit. Dashboard vận hành cũng nên có metric riêng: số interaction nhận được, số command lưu thành công, số nghiệp vụ hoàn tất, số bị từ chối và số ở trạng thái `UNKNOWN`.

## Kiểm thử acknowledgment và xác nhận nghiệp vụ

Kiểm thử cần xác minh hai lớp độc lập:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Request chữ ký hợp lệ, outbox commit thành công | Endpoint trả HTTP 200 trong SLA; command ở `QUEUED` |
| Chữ ký sai hoặc timestamp quá cũ | Request bị từ chối; không tạo business command |
| Outbox/database lỗi trước khi commit | Không trả acknowledgment thành công; có log/metric lỗi |
| Worker chưa chạy nhưng command đã lưu | Slack đã được acknowledgment; nghiệp vụ vẫn chưa được báo thành công |
| Người dùng có quyền, ticket còn OPEN | Business transaction commit; trạng thái `SUCCEEDED` |
| Người dùng không có quyền | Business result `REJECTED`; không đổi ticket |
| Ticket đã được nhận trước đó | Không gán lại; trả trạng thái hiện tại |
| Hai click cùng lúc | Chỉ một state transition thắng theo điều kiện/unique key |
| Slack message update thất bại sau commit | Không chạy lại state transition; retry riêng thao tác cập nhật UI |
| Business timeout với commit chưa rõ | Ghi `UNKNOWN`, đọc lại trạng thái trước khi thực hiện lại |
| Slack không nhận response nhưng command đã lưu | Interaction gửi lại không tạo side effect nghiệp vụ trùng |
| Callback hoặc worker ném exception | Lỗi được ghi nhận; trạng thái không bị đánh dấu `SUCCEEDED` giả |

Nên dùng test clock hoặc latch để kiểm tra thời gian phản hồi endpoint mà không dựa vào `Thread.sleep()` dài. Mock outbox, business service và Slack updater riêng biệt để xác nhận mỗi lớp chỉ chịu trách nhiệm cho trạng thái của mình. Integration test trên workspace staging cần thử button thật, chữ ký hợp lệ và phản hồi message sau khi nghiệp vụ hoàn tất.

## Checklist trước khi phát hành

- [ ] Endpoint xác minh chữ ký Slack trên raw body trước khi parse payload.
- [ ] Endpoint phản hồi acknowledgment kỹ thuật trong SLA tương tác của Slack.
- [ ] Command được lưu bền vững trước khi trả HTTP 200 nếu cần xử lý bất đồng bộ.
- [ ] HTTP 200 không được ghi nhận như business success.
- [ ] Worker kiểm tra workspace, user, quyền và trạng thái đối tượng nguồn.
- [ ] State transition và audit được commit trong transaction nghiệp vụ.
- [ ] Command có idempotency key và quy tắc chống hai lần nhận cùng ticket.
- [ ] Có trạng thái `QUEUED`, `PROCESSING`, `SUCCEEDED`, `REJECTED`, `FAILED` và `UNKNOWN` phù hợp.
- [ ] Slack message chỉ hiển thị “đã hoàn tất” sau khi có kết quả nghiệp vụ đã xác nhận.
- [ ] Lỗi cập nhật Slack sau commit không làm chạy lại nghiệp vụ.
- [ ] Có reconciliation cho timeout hoặc mất acknowledgment khi command có thể đã lưu.
- [ ] Log không chứa Signing Secret, bot token, `response_url` hoặc dữ liệu nhạy cảm.
- [ ] Kiểm thử riêng HTTP acknowledgment, enqueue và business commit.

## Kết luận

Acknowledgment kỹ thuật và xác nhận nghiệp vụ là hai kết quả khác nhau. Với Slack Interactivity, backend cần xác minh request và phản hồi nhanh, thường trong khoảng 3 giây; HTTP 200 hoặc `ack()` chỉ xác nhận tầng giao tiếp. Xác nhận nghiệp vụ chỉ được đưa ra sau khi hệ thống nguồn kiểm tra danh tính, quyền, trạng thái và commit thay đổi. Với tác vụ dài, lưu command bền vững trước acknowledgment rồi xử lý bất đồng bộ; cập nhật Slack message theo kết quả cuối cùng. Phân biệt rõ `RECEIVED`, `QUEUED`, `SUCCEEDED` và `REJECTED`, đồng thời thiết kế idempotency để click lặp hoặc response bị mất không tạo side effect trùng.
