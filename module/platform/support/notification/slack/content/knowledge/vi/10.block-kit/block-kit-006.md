# block_id, action_id, value và định danh thành phần tương tác

Block Kit cho phép một message Slack chứa các thành phần người dùng có thể thao tác như button, select menu, date picker và overflow menu. Khi người dùng tương tác, Slack gửi payload về Request URL của ứng dụng. Backend cần biết thao tác đến từ block nào, thành phần nào và đang áp dụng cho đối tượng nghiệp vụ nào. Ba trường thường dùng để liên kết thông tin đó là block_id, action_id và value.

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring dùng Slack Web API, Slack SDK và Block Kit để gửi cảnh báo, định tuyến tới channel hoặc thread và nhận thao tác từ người trực. Các định danh tương tác cần được thiết kế có chủ đích: action_id dùng để chọn handler, block_id xác định ngữ cảnh giao diện, còn value mang dữ liệu tham chiếu gọn. Chúng giúp backend hiểu ý nghĩa thao tác, nhưng không thay thế việc xác thực request, kiểm tra quyền người dùng hoặc tra cứu trạng thái nghiệp vụ ở server.

## 1. Ba trường có vai trò khác nhau

| Trường | Đặt ở đâu? | Mục đích | Ví dụ |
|---|---|---|---|
| block_id | Trên một Block Kit block | Nhận diện block hoặc vùng giao diện chứa thành phần tương tác | incident.controls.v1 |
| action_id | Trên interactive element bên trong block | Nhận diện hành động cụ thể để backend dispatch tới handler | incident.acknowledge.v1 |
| value | Trên một số interactive element, chẳng hạn button | Gửi kèm giá trị tham chiếu khi người dùng thao tác | inc_4821 |

Có thể ghi nhớ theo cách sau:

- block_id trả lời câu hỏi: thao tác phát sinh từ block nào trong message?
- action_id trả lời câu hỏi: người dùng vừa kích hoạt hành động nào?
- value trả lời câu hỏi: hành động này đang tham chiếu tới đối tượng hoặc dữ liệu nào?

Ví dụ, một cảnh báo sự cố có block hiển thị thông tin incident và một block chứa hai button. block_id có thể nhận diện vùng button; action_id phân biệt “nhận xử lý” với “đánh dấu đã khắc phục”; value chứa mã incident để backend tra cứu bản ghi tương ứng.

Các trường này là định danh và dữ liệu định tuyến của giao diện. Chúng không phải channel ID, message timestamp, user ID hay credential.

## 2. block_id: định danh block trong message

block_id là chuỗi nhận diện một block trong Block Kit. Khi Slack gửi interaction payload, block_id giúp backend biết thành phần tương tác thuộc block nào. Điều này hữu ích khi message có nhiều vùng giao diện, nhiều nhóm button hoặc nhiều bước trong một quy trình.

Ví dụ:

~~~json
{
  "type": "section",
  "block_id": "incident.summary.v1",
  "text": {
    "type": "mrkdwn",
    "text": "*Incident INC-4821*\nDatabase connection failed."
  }
}
~~~

Block summary ở ví dụ không có thao tác, nhưng vẫn có thể có block_id để nhận diện cấu trúc message. Với block chứa button, block_id sẽ xuất hiện trong action payload khi button được nhấn.

Nên đặt block_id theo vai trò của block và phiên bản cấu trúc, ví dụ:

- incident.summary.v1
- incident.controls.v1
- deployment.details.v1
- ticket.assignment.v2

Tên có ý nghĩa giúp đọc log và xử lý callback dễ hơn. Không đưa thông tin bí mật hoặc dữ liệu cá nhân vào block_id. Đây là dữ liệu giao diện được gửi lại trong payload, không phải nơi lưu trạng thái nghiệp vụ.

Slack cho phép block_id có độ dài tối đa theo schema Block Kit và yêu cầu nó là định danh của block. Khi cập nhật message, nên tạo block_id mới cho phiên bản block mới theo hướng dẫn Block Kit của Slack, thay vì tái sử dụng cùng định danh cho mọi lần render. Hãy kiểm tra giới hạn và quy tắc schema của loại block đang dùng khi xây dựng formatter.

Theo schema Block Kit hiện hành, block_id có giới hạn tối đa 255 ký tự. Hãy giữ ID ngắn, ổn định và tránh đưa cả JSON hoặc dữ liệu nghiệp vụ dài vào trường này.

## 3. action_id: định danh hành động trên interactive element

action_id được khai báo trên thành phần tương tác như button hoặc select menu. Khi người dùng thao tác, Slack gửi action_id trong payload để backend xác định handler cần chạy.

Ví dụ:

~~~json
{
  "type": "button",
  "action_id": "incident.acknowledge.v1",
  "text": {
    "type": "plain_text",
    "text": "Nhận xử lý"
  },
  "value": "inc_4821",
  "style": "primary"
}
~~~

Ở đây:

- text là nhãn hiển thị cho người dùng.
- action_id là mã hành động dành cho backend.
- value là mã incident được button tham chiếu.

Không dùng text hiển thị làm khóa dispatch. Nhãn có thể thay đổi do bản dịch, chỉnh sửa nội dung hoặc thiết kế lại giao diện. action_id nên ổn định theo ý nghĩa nghiệp vụ, ví dụ incident.acknowledge.v1, và backend có thể ánh xạ nó tới handler tương ứng.

Ví dụ, hai button có cùng value nhưng action_id khác nhau:

~~~json
{
  "type": "actions",
  "block_id": "incident.controls.v1",
  "elements": [
    {
      "type": "button",
      "action_id": "incident.acknowledge.v1",
      "text": {
        "type": "plain_text",
        "text": "Nhận xử lý"
      },
      "value": "inc_4821",
      "style": "primary"
    },
    {
      "type": "button",
      "action_id": "incident.resolve.v1",
      "text": {
        "type": "plain_text",
        "text": "Đánh dấu đã khắc phục"
      },
      "value": "inc_4821",
      "style": "danger"
    }
  ]
}
~~~

Cùng một incident có thể có nhiều hành động. Backend dựa vào action_id để phân biệt ý nghĩa, rồi dùng value và ngữ cảnh payload để xác định đối tượng cần xử lý.

Nên đặt action_id có namespace và phiên bản khi hợp đồng callback có thể thay đổi. Ví dụ incident.acknowledge.v1 giúp backend phân biệt handler cũ và mới trong giai đoạn triển khai tương thích. Không cần nhúng toàn bộ trạng thái nghiệp vụ hoặc quyền người dùng vào action_id.

action_id có giới hạn tối đa 255 ký tự theo schema Block Kit. Hãy dùng mã ngắn và duy nhất đủ để phân biệt hành động trong thiết kế của ứng dụng.

## 4. value: dữ liệu tham chiếu đi kèm thao tác

Với button, value là chuỗi tùy chọn được Slack gửi lại trong interaction payload khi button được nhấn. Ứng dụng thường dùng value để gửi một mã tham chiếu ngắn, chẳng hạn ID ticket, incident hoặc tác vụ.

Giá trị button value có giới hạn tối đa 2.000 ký tự. Dù giới hạn cho phép chuỗi dài hơn, nên chỉ gửi một mã tham chiếu ngắn và tra cứu phần dữ liệu còn lại ở backend.

Ví dụ:

~~~json
{
  "type": "button",
  "action_id": "ticket.assign.v1",
  "text": {
    "type": "plain_text",
    "text": "Nhận ticket"
  },
  "value": "ticket_7392"
}
~~~

Khi người dùng nhấn button, backend nhận value ticket_7392 và tra cứu ticket trong database. Sau đó backend kiểm tra ticket còn tồn tại, còn ở trạng thái cho phép nhận xử lý và người nhấn có quyền thực hiện thao tác hay không.

Không nên đặt access token, refresh token, webhook URL, Signing Secret, mật khẩu hoặc dữ liệu nhạy cảm vào value. Payload tương tác có thể được ghi log hoặc chuyển qua nhiều tầng xử lý; value không phải kho bí mật và không phải chữ ký xác thực.

Không coi value là bằng chứng người dùng có quyền. Người dùng có thể nhấn button cũ sau khi quyền hoặc trạng thái nghiệp vụ đã thay đổi. Backend phải tra cứu lại đối tượng và kiểm tra quyền ở thời điểm xử lý.

Với những component khác nhau, dữ liệu người dùng chọn có thể nằm ở các trường payload riêng như selected_option, selected_options, selected_date hoặc state.values. Không giả định mọi interactive element đều gửi một trường value giống button. Hãy đọc payload theo đúng loại component và schema Slack tương ứng.

## 5. Ví dụ một message có định danh đầy đủ

Một message cảnh báo có thể có block summary và block actions như sau:

~~~json
{
  "text": "Incident INC-4821 cần người phụ trách xử lý.",
  "blocks": [
    {
      "type": "section",
      "block_id": "incident.summary.v1",
      "text": {
        "type": "mrkdwn",
        "text": "*Incident INC-4821*\nDatabase connection failed.\nSeverity: High"
      }
    },
    {
      "type": "actions",
      "block_id": "incident.controls.v1",
      "elements": [
        {
          "type": "button",
          "action_id": "incident.acknowledge.v1",
          "text": {
            "type": "plain_text",
            "text": "Nhận xử lý"
          },
          "value": "inc_4821",
          "style": "primary"
        },
        {
          "type": "button",
          "action_id": "incident.resolve.v1",
          "text": {
            "type": "plain_text",
            "text": "Đánh dấu đã khắc phục"
          },
          "value": "inc_4821"
        }
      ]
    }
  ]
}
~~~

Các giá trị định danh có thể được đọc theo bảng:

| Thành phần | block_id | action_id | value |
|---|---|---|---|
| Block tóm tắt | incident.summary.v1 | Không có | Không có |
| Button nhận xử lý | incident.controls.v1 | incident.acknowledge.v1 | inc_4821 |
| Button đánh dấu khắc phục | incident.controls.v1 | incident.resolve.v1 | inc_4821 |

text ở cấp message là nội dung dự phòng, giúp message vẫn có ngữ cảnh khi blocks không được hiển thị đầy đủ. Các nhãn button là phần giao diện; logic backend cần dựa trên action_id.

## 6. Slack gửi interaction payload về backend

Để nhận callback, app cần bật Interactivity và cấu hình Request URL trỏ tới endpoint HTTPS của ứng dụng. Khi người dùng nhấn button, Slack gửi HTTP POST tới endpoint đó. Với Block Kit interaction, request thường mang payload JSON trong tham số form có tên payload; do đó endpoint cần giải mã form payload đúng cách trước khi xử lý.

Một payload block_actions rút gọn có thể trông như sau:

~~~json
{
  "type": "block_actions",
  "team": {
    "id": "T123456"
  },
  "user": {
    "id": "U123456"
  },
  "channel": {
    "id": "C123456"
  },
  "container": {
    "type": "message",
    "channel_id": "C123456",
    "message_ts": "1712345678.000200"
  },
  "message": {
    "ts": "1712345678.000200",
    "text": "Incident INC-4821 cần người phụ trách xử lý."
  },
  "actions": [
    {
      "type": "button",
      "action_id": "incident.acknowledge.v1",
      "block_id": "incident.controls.v1",
      "value": "inc_4821",
      "action_ts": "1712345680.000300"
    }
  ]
}
~~~

Payload thực tế có thể có thêm các trường như trigger_id, response_url, state, message blocks hoặc metadata tùy loại component và ngữ cảnh. Với select menu, date picker và input block, dữ liệu lựa chọn có thể nằm ở trường riêng thay vì value. Hãy ánh xạ theo schema của đúng loại interaction.

Backend thường cần kết hợp các trường:

- team.id để xác định workspace/installation.
- user.id để biết ai thực hiện thao tác.
- channel.id và container.message_ts để xác định message nguồn.
- actions[].action_id để dispatch handler.
- actions[].block_id để nhận diện block chứa thao tác.
- actions[].value nếu component gửi value.
- action_ts hoặc định danh request phù hợp để hỗ trợ audit và chống xử lý lặp.

Không phải mọi payload đều có đủ tất cả các trường này. Hãy kiểm tra null và loại payload trước khi truy cập. Không dùng channel hoặc user từ request làm bằng chứng về quyền; xác thực chữ ký request và tra installation/record tương ứng trước.

## 7. Xử lý callback trong Java/Spring

Một endpoint nhận tương tác nên thực hiện các bước nhanh:

1. Đọc raw request body và xác minh Slack signature cùng timestamp bằng Signing Secret.
2. Giải mã tham số payload và parse JSON.
3. Kiểm tra type của payload, workspace, user và action.
4. Dispatch action_id tới handler được allow-list.
5. Đưa tác vụ nghiệp vụ dài vào queue hoặc worker.
6. Xác nhận request nhanh theo thời hạn Slack yêu cầu.

Slack yêu cầu endpoint phản hồi nhanh, thường trong khoảng ba giây đối với interaction. Nếu xử lý nghiệp vụ kéo dài, hãy xác thực và ghi nhận công việc bền vững rồi trả HTTP 200 ACK, sau đó xử lý bất đồng bộ. Không giữ request mở trong lúc gọi nhiều dịch vụ nội bộ hoặc chờ thao tác database dài.

Ví dụ cấu trúc controller minh họa:

~~~java
@RestController
public class SlackInteractionController {
    private final SlackInteractionVerifier verifier;
    private final SlackInteractionDispatcher dispatcher;

    public SlackInteractionController(
            SlackInteractionVerifier verifier,
            SlackInteractionDispatcher dispatcher) {
        this.verifier = verifier;
        this.dispatcher = dispatcher;
    }

    @PostMapping(
            path = "/integrations/slack/interactions",
            consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    public ResponseEntity<Void> handle(HttpServletRequest request) {
        SlackInteractionPayload payload = verifier.verifyAndParse(request);

        dispatcher.acceptForProcessing(payload);

        return ResponseEntity.ok().build();
    }
}
~~~

SlackInteractionVerifier và SlackInteractionDispatcher là thành phần nội bộ minh họa. Verifier phải xác minh chữ ký trên raw body nguyên gốc trước khi parse hoặc chuẩn hóa dữ liệu. Cần kiểm tra header X-Slack-Signature và X-Slack-Request-Timestamp, tính chữ ký theo quy trình Slack và từ chối request có timestamp quá cũ để giảm nguy cơ phát lại. Không xác minh bằng cách serialize lại JSON đã parse vì chuỗi byte có thể khác raw body Slack đã ký.

acceptForProcessing nên ghi nhận công việc nhanh và bền vững, ví dụ gửi vào queue hoặc ghi outbox. Nếu queue không sẵn sàng, không trả ACK thành công khi payload chưa được lưu; hãy xử lý lỗi theo thiết kế retry của endpoint và ghi log an toàn.

## 8. Dispatch handler bằng action_id

Không nên viết một chuỗi if/else dựa trên text button hoặc value. Hãy dùng action_id làm khóa dispatch và để mỗi handler thực hiện validation nghiệp vụ riêng.

Ví dụ rút gọn:

~~~java
public class SlackInteractionDispatcher {
    private final Map<String, SlackActionHandler> handlers;

    public SlackInteractionDispatcher(
            List<SlackActionHandler> handlerList) {
        this.handlers = handlerList.stream().collect(
                Collectors.toUnmodifiableMap(
                        SlackActionHandler::actionId,
                        Function.identity()));
    }

    public void dispatch(SlackInteractionPayload payload) {
        for (SlackAction action : payload.actions()) {
            SlackActionHandler handler = handlers.get(action.actionId());

            if (handler == null) {
                throw new UnsupportedSlackActionException(action.actionId());
            }

            handler.handle(payload, action);
        }
    }
}
~~~

Các kiểu SlackInteractionPayload, SlackAction, SlackActionHandler và UnsupportedSlackActionException là mô hình nội bộ minh họa. Cần điều chỉnh theo DTO thực tế của Slack SDK hoặc JSON mapper trong dự án. Một số payload có thể chỉ chứa một action; một số loại interaction có cấu trúc state riêng. Không giả định mọi payload đều có actions không rỗng.

Một handler có thể xử lý hành động nhận incident:

~~~java
public class AcknowledgeIncidentHandler implements SlackActionHandler {
    private final IncidentService incidentService;

    @Override
    public String actionId() {
        return "incident.acknowledge.v1";
    }

    @Override
    public void handle(
            SlackInteractionPayload payload,
            SlackAction action) {
        String incidentId = action.value();

        incidentService.acknowledge(
                payload.teamId(),
                incidentId,
                payload.userId());
    }
}
~~~

IncidentService phải tra cứu incident theo workspace, kiểm tra trạng thái hiện tại, xác thực user có quyền nhận xử lý và bảo đảm thao tác không bị thực hiện lặp. action_id chọn handler; value chỉ đưa ra tham chiếu; quyền thực tế được quyết định từ dữ liệu server và danh tính đã xác thực.

Nếu action_id không được hỗ trợ, ghi nhận loại action và block_id đã làm sạch để chẩn đoán. Không thực thi một handler mặc định có quyền rộng chỉ vì không nhận diện được action.

## 9. Phân biệt định danh giao diện với định danh message và nghiệp vụ

Một tương tác Block Kit thường mang nhiều lớp định danh. Không nên dùng chúng thay thế lẫn nhau:

| Định danh | Ý nghĩa | Dùng để |
|---|---|---|
| block_id | Định danh block trong layout | Xác định vùng giao diện |
| action_id | Định danh thao tác trên component | Dispatch logic |
| value | Giá trị tham chiếu do message cung cấp | Tra cứu đối tượng nghiệp vụ |
| team_id | Workspace phát sinh interaction | Chọn installation và phạm vi dữ liệu |
| user_id | Người thao tác | Kiểm tra quyền và audit |
| channel_id | Channel chứa message | Xác định ngữ cảnh Slack |
| message_ts | Timestamp message nguồn | Cập nhật message hoặc xác định thread |
| thread_ts | Timestamp gốc của thread nếu có | Đăng reply trong đúng thread |
| event_id / business_id | Định danh nội bộ của hệ thống | Chống trùng và tra cứu nghiệp vụ |

Ví dụ, action_id incident.resolve.v1 không cho biết incident nào cần đóng. value inc_4821 có thể chỉ ra incident, nhưng không cho biết ai có quyền đóng. message_ts xác định message giao diện trong Slack, không thay thế khóa incident trong database. Backend cần kết hợp các giá trị đã xác thực với record nghiệp vụ để quyết định hành động.

## 10. Cập nhật message sau khi người dùng thao tác

Sau khi xử lý thành công, ứng dụng thường cập nhật message để phản ánh trạng thái mới, ví dụ button “Nhận xử lý” chuyển thành dòng “Đang được xử lý bởi ...”. Khi cập nhật bằng chat.update, cần dùng channel và ts của message nguồn từ payload hoặc record đã lưu, đồng thời dựng lại blocks với định danh phù hợp.

Luồng minh họa:

~~~mermaid
sequenceDiagram
    actor User as Người trực
    participant Slack
    participant App as Spring endpoint
    participant Queue
    participant Service as Incident service
    participant API as Slack Web API
    User->>Slack: Nhấn button Nhận xử lý
    Slack->>App: block_actions payload
    App->>App: Xác minh signature và parse payload
    App->>Queue: Ghi công việc bền vững
    App-->>Slack: HTTP 200 ACK nhanh
    Queue->>Service: Xử lý action_id và value
    Service->>Service: Kiểm tra quyền và trạng thái incident
    Service->>API: chat.update bằng channel và message_ts
    API-->>Slack: Message đã cập nhật
~~~

Khi cập nhật layout, tạo block_id mới theo phiên bản block mới theo hướng dẫn Slack. Có thể giữ action_id ổn định nếu ý nghĩa hành động không đổi; nếu thay đổi hợp đồng hoặc ý nghĩa nghiệp vụ, tạo action_id phiên bản mới và duy trì handler tương thích trong thời gian rollout.

Nếu người dùng nhấn button trên message cũ trong lúc worker đang cập nhật, backend có thể nhận action thuộc phiên bản cũ. Vì vậy, handler cần xác nhận action_id còn được hỗ trợ và kiểm tra trạng thái nghiệp vụ hiện tại trước khi thực hiện. Không dựa vào việc button còn hiển thị để kết luận hành động vẫn hợp lệ.

## 11. Bảo mật và tính toàn vẹn của dữ liệu tương tác

Các định danh Block Kit giúp backend định tuyến nhưng không tự xác thực request. Endpoint phải xác minh Slack signature và timestamp trước khi tin payload. Sau đó, cần kiểm tra:

- team.id thuộc installation đã cài app và còn hoạt động.
- user.id là người dùng hợp lệ trong workspace và có quyền thực hiện thao tác.
- channel.id và message_ts khớp với message hoặc record mà ứng dụng mong đợi.
- block_id và action_id nằm trong tập component mà ứng dụng đã phát hành.
- value là tham chiếu hợp lệ, tồn tại và thuộc đúng workspace.
- Đối tượng nghiệp vụ vẫn ở trạng thái cho phép hành động.

Không đưa quyền như admin=true, approved=true hoặc role=owner vào value rồi tin trực tiếp. Người dùng không thể tự biến một giá trị trong button thành quyền nghiệp vụ. Backend phải lấy quyền từ nguồn dữ liệu được kiểm soát và xác minh ở thời điểm xử lý.

Không đặt token hoặc dữ liệu nhạy cảm trong block_id, action_id hoặc value. Tránh nhúng dữ liệu cá nhân vào ID dễ xuất hiện trong log. Ưu tiên mã tham chiếu opaque, ngắn và tra cứu được ở server.

## 12. Chống xử lý lặp và thao tác cạnh tranh

Người dùng có thể nhấn button nhiều lần, Slack có thể gửi lại request trong một số tình huống hoặc worker có thể xử lý cùng một payload nhiều lần do retry của queue. Handler phải có tính idempotent ở mức nghiệp vụ.

Ví dụ, khi nhận incident:

1. Tra incident bằng workspace_id và incident ID.
2. Kiểm tra trạng thái hiện tại.
3. Dùng transaction hoặc cập nhật có điều kiện để chuyển từ OPEN sang ACKNOWLEDGED.
4. Nếu incident đã được người khác nhận, trả kết quả phù hợp thay vì ghi đè người phụ trách.
5. Lưu audit record cho thao tác đã chấp nhận hoặc bị từ chối.
6. Cập nhật message Slack theo trạng thái cuối cùng.

Có thể dùng action_ts kết hợp với workspace, user, message và action để hỗ trợ nhận diện callback, nhưng không nên phụ thuộc duy nhất vào timestamp để chống trùng. Khóa idempotency nội bộ cần phản ánh thao tác nghiệp vụ, chẳng hạn incident_id + action_type + transition version. Ràng buộc database hoặc cập nhật có điều kiện giúp tránh hai worker cùng nhận một incident.

## 13. Kiểm thử block_id, action_id và value

Tách formatter, parser, dispatcher và handler để có thể kiểm thử mà không cần Slack workspace thật. Những trường hợp cần xác minh:

1. Mỗi block có block_id phù hợp và không bị dùng nhầm giữa các block trong cùng message.
2. Mỗi interactive element có action_id ổn định, có ý nghĩa và nằm trong allow-list.
3. Button gửi đúng value tham chiếu đối tượng nghiệp vụ.
4. Callback trả về đúng block_id, action_id và value cho button được nhấn.
5. Select menu và date picker được parse theo trường dữ liệu riêng của component, không giả định luôn có value.
6. Action không được hỗ trợ bị từ chối an toàn.
7. Callback có signature sai hoặc timestamp quá cũ bị từ chối.
8. Workspace, user, channel và message không khớp record thì handler không thực hiện nghiệp vụ.
9. value giả mạo, không tồn tại hoặc thuộc workspace khác bị từ chối.
10. Nhấn lặp không tạo chuyển trạng thái nghiệp vụ hai lần.
11. Message cũ với action_id phiên bản cũ được xử lý theo chính sách tương thích hoặc từ chối rõ ràng.
12. Endpoint ACK nhanh và công việc dài được xử lý bất đồng bộ.
13. Log không chứa token, Signing Secret hoặc dữ liệu nhạy cảm.

Ví dụ unit test cho dispatch:

~~~java
@Test
void routesAcknowledgeActionToItsHandler() {
    SlackActionHandler handler = mock(SlackActionHandler.class);
    when(handler.actionId()).thenReturn("incident.acknowledge.v1");

    SlackInteractionDispatcher dispatcher =
            new SlackInteractionDispatcher(List.of(handler));

    SlackInteractionPayload payload = payloadWithAction(
            "incident.acknowledge.v1",
            "incident.controls.v1",
            "inc_4821");

    dispatcher.dispatch(payload);

    verify(handler).handle(eq(payload), any(SlackAction.class));
}
~~~

Đây là kiểm thử minh họa cho bộ dispatch nội bộ. Cần có thêm test cho signature verification, quyền user và cập nhật trạng thái database. Kiểm thử tích hợp cuối cùng nên dùng workspace thử nghiệm, channel riêng và incident giả lập; không thực hiện thao tác thật trên ticket hoặc sự cố production.

## 14. Checklist trước khi phát hành Block Kit tương tác

- [ ] block_id nhận diện rõ block và được quản lý theo phiên bản layout.
- [ ] action_id xác định hành động nghiệp vụ, không phụ thuộc nhãn button.
- [ ] value chỉ chứa mã tham chiếu cần thiết, không chứa bí mật hoặc quyền.
- [ ] Backend xử lý payload theo đúng loại component và kiểm tra trường có thể thiếu.
- [ ] Request được xác minh bằng Slack signature trên raw body và timestamp.
- [ ] team, user, channel, message và đối tượng nghiệp vụ được kiểm tra ở server.
- [ ] action_id được dispatch qua allow-list handler.
- [ ] Handler kiểm tra quyền và trạng thái mới nhất trước khi thay đổi nghiệp vụ.
- [ ] Có ACK nhanh và queue/outbox cho tác vụ dài.
- [ ] Có idempotency để chống nhấn lặp và xử lý cạnh tranh.
- [ ] Khi cập nhật message, block_id được quản lý theo phiên bản mới.
- [ ] Đã kiểm thử callback hợp lệ, callback sai chữ ký, value giả mạo và action cũ.
- [ ] Log không để lộ credential hoặc dữ liệu nhạy cảm.

block_id, action_id và value giúp nối giao diện Block Kit với logic backend một cách rõ ràng. Khi dùng block_id để nhận diện vùng giao diện, action_id để dispatch hành động và value để tham chiếu dữ liệu, ứng dụng Java/Spring có thể xử lý tương tác đúng đối tượng. Kết hợp với xác minh chữ ký, kiểm tra quyền server-side, ACK nhanh và xử lý idempotent, các button và menu trong Slack trở thành một phần đáng tin cậy của quy trình thông báo và vận hành.
