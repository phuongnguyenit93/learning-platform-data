# Phản hồi riêng cho người thao tác mà không làm nhiễu channel

Khi một người nhấn button, chọn menu hoặc gửi form trong Slack, ứng dụng thường cần xác nhận thao tác, báo lỗi nhập liệu hoặc trả kết quả riêng cho chính người đó. Nếu gửi mỗi phản hồi vào channel, những thông tin cá nhân như “bạn không có quyền”, “dữ liệu chưa hợp lệ” hoặc “thao tác đã được nhận” sẽ làm cuộc trao đổi chung bị nhiễu. Slack cung cấp ephemeral message và interaction response để ứng dụng phản hồi riêng trong ngữ cảnh conversation.

Với SUPPORT_NOTIFICATION_SLACK trên Java/Spring, hãy xác định người thao tác từ interaction payload đã được xác minh, xác nhận nhanh request với Slack, rồi gửi kết quả riêng bằng chat.postEphemeral hoặc response_url của interaction. Dùng message thông thường hoặc thread khi thông tin cần được cả nhóm theo dõi. Ephemeral phù hợp với phản hồi ngắn cho một người; nó không phải kênh lưu trữ bền vững và không bảo đảm người dùng chắc chắn đã nhận hoặc đọc nội dung.

## 1. Vì sao nên phản hồi riêng?

Một interaction thường có hai nhóm thông tin:

- **Thông tin chung:** incident đã được nhận xử lý, trạng thái dịch vụ thay đổi, hoặc một quyết định cần cả nhóm biết.
- **Thông tin riêng cho người thao tác:** thao tác của bạn đã được ghi nhận, bạn thiếu quyền, trường nhập chưa hợp lệ hoặc một lựa chọn không áp dụng cho tài khoản của bạn.

Thông tin chung nên nằm trong message channel hoặc thread. Phản hồi chỉ dành cho người vừa thao tác nên được gửi riêng. Nếu mọi thao tác đều tạo thêm message vào channel, mỗi lần người dùng mở menu, chọn filter hoặc gặp lỗi validation sẽ làm channel có thêm nội dung không cần thiết.

| Tình huống | Nơi phản hồi phù hợp | Lý do |
|---|---|---|
| Người dùng nhấn “Nhận xử lý” và thao tác thành công | Ephemeral cho người nhấn; cập nhật message chung nếu trạng thái cần chia sẻ | Người thao tác cần xác nhận; cả nhóm có thể cần thấy người phụ trách |
| Người dùng không có quyền nhận incident | Ephemeral | Lỗi chỉ liên quan tới người thao tác |
| Người dùng chọn filter hoặc mở menu | Ephemeral hoặc cập nhật view | Không cần tạo message mới trong channel |
| Người dùng submit modal thiếu dữ liệu | Lỗi validation trong modal hoặc phản hồi riêng | Người dùng cần sửa dữ liệu, channel không cần biết |
| Incident chuyển sang trạng thái RESOLVED | Message channel/thread hoặc cập nhật message gốc | Đây là thay đổi trạng thái chung |
| Hệ thống không thể xử lý thao tác do lỗi tạm thời | Ephemeral cho người thao tác; log/metric cho vận hành | Không biến lỗi riêng thành channel noise |

Một phản hồi riêng không đồng nghĩa với một hành động nghiệp vụ riêng đã được chấp thuận. Ví dụ, gửi ephemeral “Đã nhận yêu cầu” chỉ xác nhận hệ thống nhận thao tác; chỉ gửi “Bạn đã được giao incident” sau khi transaction phân công thành công.

## 2. Hai cách gửi phản hồi riêng

Slack có hai cơ chế thường dùng. Chọn theo ngữ cảnh và vòng đời phản hồi.

### chat.postEphemeral

chat.postEphemeral gửi một ephemeral message tới một user trong một conversation cụ thể. Request cần có channel và user; có thể gửi text hoặc Block Kit. Đây là lựa chọn phù hợp khi backend cần chủ động gửi phản hồi sau khi kiểm tra nghiệp vụ hoặc sau một tác vụ bất đồng bộ.

Đặc điểm:

- Chỉ user được chỉ định nhìn thấy nội dung trong conversation đó.
- User phải thuộc conversation phù hợp; bot cần quyền truy cập conversation.
- Bot token cần scope phù hợp, thường là chat:write.
- Ephemeral không được lưu như message thông thường trong lịch sử channel.
- Slack không bảo đảm ephemeral message luôn được giao tới người dùng.
- Không dùng chat.update hoặc chat.delete để quản lý ephemeral như message bền vững.

### response_url từ interaction payload

Khi Slack gửi interactive payload tới ứng dụng, payload có thể chứa response_url. Đây là URL phản hồi dành riêng cho interaction đó. Ứng dụng có thể POST một response tới URL này để gửi ephemeral message hoặc, nếu chủ đích là thông báo cho cả channel, chọn response type in_channel.

Để tránh làm nhiễu channel, hãy đặt rõ:

~~~json
{
  "response_type": "ephemeral",
  "text": "Yêu cầu nhận xử lý đã được ghi nhận."
}
~~~

Nếu không có nhu cầu thông báo công khai, không đặt response_type thành in_channel. response_url gắn với một interaction cụ thể, có thời hạn và giới hạn sử dụng; không coi nó là webhook URL lâu dài hoặc dùng cho một message không liên quan.

### So sánh nhanh

| Tiêu chí | chat.postEphemeral | response_url |
|---|---|---|
| Ngữ cảnh | Chủ động gửi tới user trong conversation | Phản hồi interaction đã phát sinh URL |
| Định danh người nhận | Truyền channel và user | Slack gắn URL với interaction; response type chọn cách hiển thị |
| Credential | Bot token của đúng installation | URL riêng do Slack gửi trong payload |
| Dùng sau xử lý bất đồng bộ | Có, trong giới hạn nghiệp vụ và quyền | Có thể, nhưng phải còn hiệu lực và tuân thủ giới hạn của URL |
| Gửi công khai vào channel | Không phải mục tiêu của method | Có thể nếu chọn in_channel |
| Quản lý lâu dài | Không phù hợp | Không phù hợp |

Không cần dùng cả hai cho mọi thao tác. Chọn một cơ chế làm đường phản hồi chính để tránh gửi hai lời xác nhận cho cùng một lần nhấn.

## 3. Phân biệt acknowledgement với phản hồi cho người dùng

Khi Slack gửi interaction tới endpoint của ứng dụng, endpoint cần acknowledgement nhanh. Slack yêu cầu ứng dụng xác nhận interaction trong khoảng thời gian ngắn (thông thường là 3 giây). Acknowledgement chỉ cho Slack biết ứng dụng đã nhận request; nó không nhất thiết là nội dung người dùng nhìn thấy.

Có ba việc khác nhau:

1. **Xác minh request:** kiểm tra chữ ký Slack và ngữ cảnh workspace.
2. **Acknowledgement:** trả response HTTP đúng hạn để Slack không coi interaction là timeout.
3. **User feedback:** gửi ephemeral message, dùng response_url hoặc cập nhật view để người thao tác biết kết quả.

Không đợi gọi Slack Web API, truy vấn nhiều hệ thống hoặc chạy tác vụ dài rồi mới acknowledgement. Nếu xử lý nghiệp vụ mất thời gian, xác minh và kiểm tra đầu vào tối thiểu, enqueue công việc, acknowledgement nhanh, sau đó gửi kết quả riêng khi hoàn tất.

Luồng xử lý gợi ý:

~~~mermaid
sequenceDiagram
    participant U as Slack user
    participant S as Slack
    participant A as Spring endpoint
    participant Q as Job queue
    participant W as Worker
    U->>S: Nhấn button
    S->>A: Interactive payload
    A->>A: Verify signature và workspace
    A->>Q: Enqueue action nếu cần xử lý dài
    A-->>S: Acknowledge nhanh
    S-->>U: Kết thúc trạng thái chờ interaction
    Q->>W: Xử lý nghiệp vụ
    W->>W: Kiểm tra quyền và cập nhật dữ liệu
    W->>S: Gửi ephemeral response
    S-->>U: Hiển thị phản hồi riêng
~~~

Nếu có thể hoàn tất nghiệp vụ rất nhanh, endpoint vẫn nên tránh phụ thuộc vào một network call Slack thứ hai trước acknowledgement. Acknowledge trước rồi gửi phản hồi riêng sau đó sẽ giúp endpoint không bị quá hạn khi Slack API chậm.

## 4. Xác định đúng người thao tác từ payload

Trong interaction payload, user.id xác định người vừa kích hoạt action. Đây là người nhận phản hồi riêng. Không lấy user ID từ value của button hoặc từ một trường do client tự gửi lên để quyết định ai được nhận thông báo.

Các trường thường cần dùng:

| Trường payload | Vai trò |
|---|---|
| user.id | User đã thao tác |
| team.id | Workspace phát sinh interaction |
| channel.id | Conversation chứa message/action nếu payload có trường này |
| message.ts hoặc container reference | Xác định message/view liên quan tùy loại interaction |
| actions[].action_id | Định tuyến tới handler của thao tác |
| actions[].value | Mã tham chiếu nghiệp vụ do ứng dụng đặt |
| response_url | Đường phản hồi cho interaction nếu Slack cung cấp |

Ứng dụng phải xác minh chữ ký request bằng signing secret trước khi tin payload. Trong HTTP mode, tính chữ ký từ raw request body cùng timestamp header theo quy tắc Slack; kiểm tra timestamp đủ mới để chống replay. Sau đó xác định installation từ team.id/enterprise context và kiểm tra user có quyền thực hiện nghiệp vụ.

Ví dụ: button có value = INC-1042. Giá trị này chỉ giúp backend tìm incident. Backend vẫn phải kiểm tra user trong payload.user.id có quyền nhận incident đó và incident còn ở trạng thái cho phép phân công. Không coi action_id hoặc value là bằng chứng xác thực hay ủy quyền.

## 5. Gửi ephemeral bằng Java Slack SDK

Ví dụ dưới đây gửi xác nhận riêng tới người vừa nhấn button. MethodsClient phải được resolve từ bot token của đúng installation/workspace:

~~~java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostEphemeralResponse;

public class SlackPrivateFeedbackSender {
    private final MethodsClient methods;

    public SlackPrivateFeedbackSender(MethodsClient methods) {
        this.methods = methods;
    }

    public void sendPrivateMessage(
        String channelId,
        String actorUserId,
        String message
    ) throws Exception {
        ChatPostEphemeralResponse response = methods.chatPostEphemeral(request -> request
            .channel(channelId)
            .user(actorUserId)
            .text(message)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack ephemeral response failed: " + response.getError()
            );
        }
    }
}
~~~

Phản hồi isOk() cho biết Slack chấp nhận request theo kết quả method; không chứng minh người dùng đã đọc hoặc chắc chắn đã thấy ephemeral. Nếu Slack trả user_not_in_channel, channel_not_found, missing_scope hoặc lỗi khác, phân loại theo error code và không retry mù quáng.

Nếu cần dùng Block Kit, truyền danh sách blocks cùng fallback text phù hợp:

~~~java
List<LayoutBlock> blocks = Blocks.asBlocks(
    SectionBlock.builder()
        .text(MarkdownTextObject.builder()
            .text("*Đã nhận yêu cầu*\nIncident INC-1042 đang được kiểm tra.")
            .build())
        .build()
);

ChatPostEphemeralResponse response = methods.chatPostEphemeral(request -> request
    .channel(channelId)
    .user(actorUserId)
    .text("Đã nhận yêu cầu xử lý incident INC-1042.")
    .blocks(blocks)
);
~~~

Không đưa thông tin bí mật, token hoặc dữ liệu khách hàng nhạy cảm vào text, value hay block chỉ vì message là ephemeral. Ephemeral giới hạn người nhìn thấy trong conversation, nhưng không phải kho bí mật hoặc cơ chế mã hóa đầu cuối do ứng dụng kiểm soát.

## 6. Dùng response_url với response type ephemeral

Khi muốn phản hồi ngay trong ngữ cảnh interaction, có thể POST tới response_url mà Slack cung cấp. Payload có thể chứa response_type: ephemeral cùng text hoặc blocks.

Ví dụ request:

~~~http
POST <response_url>
Content-Type: application/json

{
  "response_type": "ephemeral",
  "text": "Bạn không có quyền nhận incident này. Hãy liên hệ nhóm trực."
}
~~~

Có thể gửi Block Kit:

~~~json
{
  "response_type": "ephemeral",
  "text": "Không thể nhận incident INC-1042.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Không thể nhận incident INC-1042*\nBạn không thuộc nhóm được phân công cho dịch vụ này."
      }
    }
  ]
}
~~~

Response URL có thể hỗ trợ các trường như replace_original hoặc delete_original trong những ngữ cảnh interaction phù hợp. Chỉ dùng chúng khi thực sự muốn thay thế hoặc xóa response gốc của interaction. Đây không phải quyền tổng quát để sửa bất kỳ message nào trong Slack.

Hãy xem response_url như credential ngắn hạn:

- Chỉ dùng cho interaction đã cung cấp URL.
- Không log URL, không gửi URL về browser và không lưu như cấu hình lâu dài.
- Dùng sớm trong thời hạn và giới hạn sử dụng Slack quy định.
- Nếu enqueue để xử lý bất đồng bộ, lưu tạm trong kho bảo mật với TTL ngắn và giới hạn quyền đọc.
- Nếu URL hết hạn, chọn phương thức phản hồi khác chỉ khi có đủ channel, user và quyền phù hợp; không thử URL cũ vô hạn.

Nếu endpoint nhận request đã trả acknowledgement, một phản hồi qua response_url sau đó là follow-up. Không trả thêm một HTTP response thứ hai về request ban đầu.

## 7. Thiết kế luồng thao tác thành công và thất bại

Một interaction nên có phản hồi riêng cho những kết quả mà người thao tác cần biết:

| Kết quả nghiệp vụ | Phản hồi riêng gợi ý | Thông tin chung |
|---|---|---|
| Nhận xử lý thành công | “Bạn đã được giao INC-1042.” | Cập nhật message gốc thành “Đang được xử lý bởi …” nếu cả nhóm cần biết |
| Incident đã có người nhận | “INC-1042 đã được Alice nhận trước đó.” | Giữ trạng thái message chung hiện tại |
| User không đủ quyền | “Bạn không thuộc nhóm được phép nhận incident này.” | Không cần đăng thêm message channel |
| Incident đã đóng | “Incident đã được đóng; thao tác không còn hiệu lực.” | Message chung đã thể hiện trạng thái đóng |
| Hệ thống đang xử lý | “Đã nhận yêu cầu. Kết quả sẽ được gửi riêng.” | Không tạo message mới trong channel |
| Lỗi tạm thời | “Chưa thể hoàn tất. Vui lòng thử lại sau.” | Log/metric và alert vận hành ở hệ thống phù hợp |

Phản hồi phải khớp với kết quả đã commit. Nếu phân công incident thất bại vì một người khác vừa nhận, không gửi “Bạn đã được giao”. Nếu transaction đã commit nhưng gửi ephemeral thất bại, không rollback phân công; ghi nhận delivery riêng và dùng cơ chế phản hồi thay thế phù hợp.

Với tác vụ dài, gửi một ephemeral xác nhận tiếp nhận nếu cần, rồi gửi một follow-up khi hoàn tất. Tránh gửi nhiều thông điệp tiến độ liên tục cho cùng người; dùng một response được cập nhật trong interaction context khi cơ chế cho phép, hoặc chỉ gửi kết quả cuối cùng.

## 8. Tránh gửi nhầm vào channel

Các lỗi thiết kế phổ biến:

- Dùng chat.postMessage cho mọi phản hồi validation, khiến lỗi cá nhân xuất hiện trong channel.
- Đặt response_type = in_channel theo mặc định dù chỉ muốn xác nhận riêng.
- Dùng sai user ID và gửi ephemeral cho người tạo message thay vì người vừa nhấn action.
- Gửi một ephemeral cho từng thành viên channel thay vì chỉ cho actor.
- Đăng cả ephemeral và message channel với cùng nội dung mà không có lý do nghiệp vụ.
- Khi ephemeral thất bại, tự động chuyển sang channel công khai, làm lộ nội dung riêng.

Để phòng tránh:

1. Tạo một interface rõ nghĩa như sendPrivateFeedback(actor, conversation, message).
2. Không dùng cùng một method cho ephemeral và in_channel nếu có thể khiến caller chọn nhầm.
3. Đặt response type rõ ràng là ephemeral.
4. Dùng actor ID từ payload đã xác minh.
5. Có test khẳng định nhánh phản hồi riêng không gọi chat.postMessage.
6. Chỉ tạo thông báo channel khi nội dung là thay đổi trạng thái chung đã được xác nhận.

Một phương án thiết kế là tách hai service: SlackPrivateFeedbackSender cho phản hồi actor và SlackChannelNotifier cho thông báo nhóm. Việc tách này giúp code review nhận ra ngay nơi nào có thể phát sinh channel noise.

## 9. Bảo mật, quyền và dữ liệu riêng tư

Phản hồi ephemeral vẫn cần cùng kỷ luật bảo mật như message thông thường:

- Xác minh signing secret trước khi xử lý interactive payload.
- Kiểm tra workspace/install identity và quyền của user trước khi thực hiện action.
- Resolve bot token từ installation đúng; không dùng token của workspace khác.
- Chỉ gửi tới user có liên quan và conversation mà user thuộc về.
- Không đưa token, signing secret, response URL, mật khẩu hoặc dữ liệu thanh toán vào message.
- Redact thông tin khách hàng và log/stack trace trước khi gửi.
- Không ghi response URL hoặc toàn bộ payload vào log.
- Giới hạn nội dung theo schema Block Kit và kiểm tra URL nếu có liên kết.

Ephemeral giúp giảm người nhìn thấy trong channel, nhưng không phải cơ chế kiểm soát truy cập dữ liệu nghiệp vụ. Backend vẫn phải kiểm tra authorization. Nếu thông tin quá nhạy cảm để hiển thị trong Slack, hãy trả hướng dẫn tới hệ thống nội bộ có xác thực thay vì đưa dữ liệu vào ephemeral.

## 10. Xử lý lỗi và retry có giới hạn

Ephemeral thường gắn với thao tác vừa xảy ra nên độ hữu ích giảm nhanh. Không áp dụng retry dài như một cảnh báo bền vững:

| Lỗi | Cách xử lý |
|---|---|
| missing_scope | Sửa scope và cài đặt/ủy quyền lại; không retry liên tục |
| invalid_auth, token_revoked | Khôi phục credential của đúng installation |
| user_not_in_channel | Kiểm tra user và conversation; không chuyển nội dung sang channel |
| channel_not_found | Kiểm tra channel ID và workspace |
| invalid_blocks, invalid_arguments | Sửa payload hoặc tham số trước khi thử lại |
| HTTP 429 | Tôn trọng Retry-After; chỉ retry nếu phản hồi vẫn còn hữu ích |
| HTTP 5xx hoặc lỗi mạng | Retry ngắn, có giới hạn; xử lý kết quả timeout không xác định |
| response_url hết hạn | Không retry URL cũ; cân nhắc chat.postEphemeral nếu có context và quyền phù hợp |

chat.postEphemeral không bảo đảm delivery. Nếu phản hồi không gửi được, ghi log/metric an toàn và cân nhắc cách khác phù hợp với trải nghiệm, ví dụ cập nhật trạng thái view hoặc cho phép người dùng kiểm tra lại trạng thái. Không tự động công khai lỗi cá nhân trong channel để bù cho ephemeral thất bại.

Nếu action có thể được nhấn nhiều lần, bảo vệ nghiệp vụ bằng idempotency hoặc kiểm tra trạng thái. Ví dụ, thao tác “Nhận xử lý” phải xác nhận incident chưa được gán trước khi cập nhật. Việc gửi ephemeral hai lần không được làm phân công nghiệp vụ diễn ra hai lần.

## 11. Ví dụ kiến trúc Spring: acknowledge nhanh, phản hồi sau

Controller nhận interaction nên thực hiện các bước nhanh: xác minh chữ ký, parse payload, kiểm tra các trường tối thiểu, enqueue công việc và trả acknowledgement. Việc gọi Slack để gửi follow-up được xử lý ở service/worker riêng.

~~~java
@RestController
@RequestMapping("/slack/interactions")
public class SlackInteractionController {
    private final SlackSignatureVerifier signatureVerifier;
    private final InteractionParser parser;
    private final InteractionJobQueue jobs;

    public SlackInteractionController(
        SlackSignatureVerifier signatureVerifier,
        InteractionParser parser,
        InteractionJobQueue jobs
    ) {
        this.signatureVerifier = signatureVerifier;
        this.parser = parser;
        this.jobs = jobs;
    }

    @PostMapping(consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    public ResponseEntity<Void> handle(
        @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
        @RequestHeader("X-Slack-Signature") String signature,
        @RequestBody String rawBody
    ) {
        signatureVerifier.verify(timestamp, signature, rawBody);
        String rawPayload = parser.extractPayload(rawBody);

        SlackInteraction interaction = parser.parse(rawPayload);
        jobs.enqueue(interaction);

        return ResponseEntity.ok().build();
    }
}
~~~

Đây là skeleton minh họa. Cách lấy raw body phải bảo đảm chữ ký được tính trên đúng bytes/string mà Slack gửi, trước khi form parser biến đổi nội dung. enqueue cần nhanh và có xử lý khi queue không nhận được job; không trả 200 rồi âm thầm bỏ interaction. Nếu dùng Spring MVC filter/converter, thiết kế để giữ raw body phục vụ signature verification.

Worker xử lý nghiệp vụ:

~~~java
@Component
public class SlackInteractionWorker {
    private final IncidentAssignmentService assignments;
    private final SlackPrivateFeedbackSender feedback;
    private final SlackInstallationResolver installations;

    public void process(SlackInteraction interaction) {
        String actorUserId = interaction.userId();
        String channelId = interaction.channelId();
        String incidentId = interaction.actionValue();

        SlackPrivateFeedbackSender feedbackSender =
            installations.feedbackSenderFor(interaction.teamId());
        try {
            AssignmentResult result = assignments.assignIfAllowed(
                incidentId,
                actorUserId
            );
            feedbackSender.sendPrivateMessage(
                channelId,
                actorUserId,
                result.privateMessage()
            );
        } catch (AccessDeniedException ex) {
            feedbackSender.sendPrivateMessage(
                channelId,
                actorUserId,
                "Bạn không có quyền nhận incident này."
            );
        }
    }
}
~~~

Đoạn worker minh họa luồng trách nhiệm, không phải lớp đầy đủ có thể biên dịch ngay. Trong triển khai, resolve installation và MethodsClient theo đúng team/enterprise context, phân loại lỗi Slack, xử lý duplicate action và bảo đảm không gửi ephemeral trước khi biết kết quả transaction. Không truyền raw token vào job; chỉ lưu installation reference và dữ liệu tối thiểu cần thiết.

## 12. Kiểm thử phản hồi riêng và channel noise

Kiểm thử phải xác nhận ai nhìn thấy phản hồi và loại message nào được tạo:

1. **Actor nhận phản hồi:** user A nhấn button; ephemeral được gửi với đúng user = A.
2. **Người khác không nhận phản hồi:** user B trong cùng channel không được gửi ephemeral của A.
3. **Không tạo channel message:** nhánh phản hồi riêng không gọi chat.postMessage và không chọn response_type = in_channel.
4. **Sai quyền:** user không đủ quyền nhận ephemeral báo lỗi riêng; dữ liệu nghiệp vụ không thay đổi.
5. **Thành công:** transaction phân công commit trước khi gửi xác nhận thành công.
6. **Lỗi nghiệp vụ:** nếu transaction rollback, không gửi nội dung nói rằng thao tác đã thành công.
7. **Acknowledgement:** endpoint trả ack trong thời hạn Slack yêu cầu, kể cả khi Slack Web API chậm.
8. **Chữ ký không hợp lệ:** request bị từ chối trước khi enqueue hoặc gửi feedback.
9. **Workspace mapping:** token/installation được chọn theo workspace của payload.
10. **response_url:** response type được đặt rõ là ephemeral; URL không xuất hiện trong log.
11. **URL hết hạn:** worker không retry vô hạn và không chuyển phản hồi riêng sang channel.
12. **Rate limit:** HTTP 429 tuân theo Retry-After nhưng bỏ qua nếu feedback đã hết giá trị.
13. **Double click:** action lặp không tạo phân công hai lần; phản hồi mô tả trạng thái thực tế.
14. **Dữ liệu nhạy cảm:** token, secret và dữ liệu không cần thiết không xuất hiện trong blocks.
15. **Ephemeral không bền vững:** hệ thống không dựa vào nó làm audit record hoặc bằng chứng người dùng đã đọc.

Trong unit test, mock MethodsClient để xác nhận chat.postEphemeral nhận đúng channel/user và nội dung. Với response URL, mock HTTP client và kiểm tra JSON có response_type = ephemeral. Integration test nên dùng workspace thử nghiệm với hai user trong cùng channel để xác nhận phản hồi riêng không tạo thêm message công khai.

## 13. Checklist trước khi gửi phản hồi

- Đây là kết quả riêng cho người thao tác hay thay đổi cần cả nhóm biết?
- Actor ID lấy từ interaction payload đã được xác minh chưa?
- Request signature, timestamp và workspace/install identity đã được kiểm tra chưa?
- Backend đã kiểm tra quyền và trạng thái nghiệp vụ trước khi báo thành công chưa?
- Endpoint đã acknowledgement nhanh, không chờ network call dài chưa?
- Chọn chat.postEphemeral hay response_url theo đúng ngữ cảnh?
- Nếu dùng response URL, response type có được đặt rõ là ephemeral không?
- Bot token thuộc đúng installation và có quyền truy cập conversation không?
- User có thuộc conversation phù hợp không?
- Nội dung có tránh secret và dữ liệu nhạy cảm không?
- Lỗi gửi có retry ngắn, tôn trọng Retry-After và không chuyển công khai tự động không?
- Có test khẳng định phản hồi riêng không tạo channel message không?

Phản hồi riêng giúp người thao tác hiểu kết quả mà không biến channel thành luồng log của mọi lần nhấn button. Hãy dùng chat.postEphemeral khi backend cần chủ động gửi tới một user trong conversation, hoặc dùng response_url với response_type: ephemeral cho interaction hiện tại. Xác minh actor và quyền trước khi phản hồi, acknowledgement nhanh, gửi nội dung khớp với kết quả nghiệp vụ và giữ thông tin chung trong message/thread khi cả nhóm thực sự cần theo dõi.
