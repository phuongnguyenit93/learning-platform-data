# Tránh vòng lặp khi ứng dụng xử lý chính thông điệp do mình gửi

Một ứng dụng Slack thường đăng message để thông báo incident, deployment hoặc trạng thái nghiệp vụ. Nếu ứng dụng cũng đăng ký Events API để đọc message trong cùng channel, Slack có thể gửi lại event tương ứng với message mà chính ứng dụng vừa tạo. Nếu handler xử lý event này như một message mới của người dùng, ứng dụng có thể tự trả lời chính nó và tạo thành vòng lặp.

Ví dụ: người dùng gửi “Payment API đang lỗi”. Bot đăng cảnh báo vào channel. Event của cảnh báo đó quay lại handler, bot hiểu nhầm là một yêu cầu mới và đăng thêm cảnh báo. Message mới lại tạo event tiếp theo. Vòng lặp có thể tiếp tục cho tới khi rate limit, queue hoặc channel bị quá tải.

Để tránh lỗi này, cần nhận diện đúng danh tính người gửi trong event, loại bỏ message do chính app/bot tạo trước khi chạy logic nghiệp vụ, đồng thời chống xử lý event trùng và xử lý retry đúng cách. Không nên dựa vào tên hiển thị của bot hoặc chỉ kiểm tra một trường duy nhất.

Bài học này tập trung vào Events API và Socket Mode trong hệ thống thông báo Slack cho Java/Spring, đặc biệt là cách phân biệt message của người dùng với message do ứng dụng tạo, kiểm soát event echo, tránh bot-to-bot loop và kiểm thử các tình huống giao nhận lặp.

## 1. Vòng lặp message hình thành như thế nào?

Một luồng phổ biến:

~~~text
Người dùng gửi message
        |
        v
Slack phát message event
        |
        v
Ứng dụng nhận event
        |
        v
Handler tạo thông báo
        |
        v
Ứng dụng gọi chat.postMessage
        |
        v
Slack đăng message của bot
        |
        v
Slack phát message event mới
        |
        +------> Handler nhận lại message của chính bot
                         |
                         v
                  Tạo thông báo tiếp
                         |
                         +------> Vòng lặp
~~~

Vấn đề không nằm ở việc Slack gửi event echo; đó là hành vi có thể xuất hiện trong luồng event. Vấn đề là ứng dụng không phân biệt nguồn gốc message trước khi thực hiện side effect.

Một vòng lặp có thể gây ra:

- Nhiều message lặp lại trong channel.
- Queue event và notification tăng nhanh.
- Web API hoặc Incoming Webhooks bị rate limit.
- Worker tiêu thụ CPU, thread và connection không cần thiết.
- Người dùng bị nhắc hoặc mention liên tục.
- Các bot khác phản hồi lẫn nhau.
- Chi phí vận hành và độ trễ xử lý tăng.

Vòng lặp không nhất thiết chỉ do một bot tự phản hồi. Hai hoặc nhiều ứng dụng có thể tạo vòng lặp chéo nếu mỗi app đều phản hồi message do app khác tạo.

## 2. Phân biệt app nhận event và người gửi message

Slack event envelope có các trường ở hai cấp khác nhau. Cần đọc đúng cấp trước khi viết bộ lọc.

Một event callback có cấu trúc khái quát:

~~~json
{
  "type": "event_callback",
  "team_id": "T012ABCDEF",
  "api_app_id": "A012OURAPP",
  "event_id": "Ev01ABCDEF",
  "event": {
    "type": "message",
    "subtype": "bot_message",
    "bot_id": "B012OURBOT",
    "channel": "C012SUPPORT",
    "ts": "1765600000.000100",
    "text": "Payment API đang được xử lý."
  }
}
~~~

Các trường quan trọng:

| Trường | Vị trí | Ý nghĩa |
|---|---|---|
| `api_app_id` | Event envelope | App đang nhận subscription/event callback |
| `event_id` | Event envelope | ID duy nhất của event để chống xử lý trùng |
| `team_id` | Event envelope | Workspace phát event |
| `event.user` | Message event | User ID gửi message; với bot có thể là bot user |
| `event.bot_id` | Message event | Bot ID của tác giả nếu message do bot tạo |
| `event.app_id` | Message event | App ID tạo message nếu Slack cung cấp |
| `event.subtype` | Message event | Loại message, ví dụ `bot_message`, `message_changed` |
| `event.channel` | Message event | Channel chứa message |
| `event.ts` | Message event | Timestamp của message |
| `event.thread_ts` | Message event | Timestamp message gốc nếu đây là reply trong thread |

**Không dùng envelope api_app_id để xác định người gửi message.** Trường này chỉ ra app nhận event. Để nhận diện message do ứng dụng tạo, hãy kiểm tra các trường của message event như app_id, bot_id và user.

Một message do bot tạo có thể có subtype là bot_message; tuy nhiên, subtype không đủ để xác định đó là bot của ứng dụng hiện tại. Workspace có thể có nhiều bot khác nhau. Bộ lọc cần so sánh danh tính event với danh sách bot identity của đúng app và installation.

Theo schema Slack, một event `bot_message` có thể không có trường `user`; ví dụ chính thức thể hiện `bot_id` là dấu hiệu nhận diện integration bot. Với granular bot permissions apps, Slack còn nêu `bot_profile` cùng `bot_id` là dấu hiệu message do bot tạo. Vì vậy, không được yêu cầu `user` phải có mặt mới nhận diện được bot.

Tên hiển thị như “Support Bot” không phải định danh đáng tin cậy. Tên có thể thay đổi, trùng nhau hoặc được tùy chỉnh; hãy dùng ID do Slack cung cấp.

## 3. Lưu danh tính bot theo workspace/installation

Một app có thể được cài ở nhiều workspace. Bot user ID và bot ID có thể khác nhau theo installation. Vì vậy, không nên hard-code một bot user ID toàn cục rồi dùng cho mọi workspace.

Có thể lưu một cấu hình identity:

~~~java
public record SlackInstallationIdentity(
    String teamId,
    String appId,
    Set<String> botIds,
    Set<String> botUserIds
) {}
~~~

Đoạn model là fragment; class thực tế cần import `java.util.Set` và bảo đảm các tập hợp identity luôn được khởi tạo, kể cả khi rỗng.

Ý nghĩa:

- `teamId`: workspace mà installation thuộc về.
- `appId`: Slack app ID của ứng dụng.
- `botIds`: các bot ID thuộc installation hoặc bot identity mà ứng dụng quản lý.
- `botUserIds`: user ID của bot tương ứng.

Nếu ứng dụng chỉ có một bot identity trong mỗi workspace, hai tập hợp có thể chỉ chứa một phần tử. Nếu app có nhiều bot identity hoặc nhiều installation, cần lưu tất cả ID được xác minh.

Khi cài đặt hoặc đồng bộ identity, có thể gọi `bots.info` với bot ID để lấy thông tin bot; response có `app_id` giúp xác định bot thuộc Slack app nào và có thể có `user_id` nếu bot tương ứng trực tiếp với một bot user account. Lưu kết quả đã xác minh vào installation record để event handler không phải gọi `bots.info` cho từng message.

Không đưa bot token vào object identity hoặc event payload. Token được lưu trong secret manager; bộ lọc chỉ cần các ID không bí mật để so sánh.

Khi xử lý event:

1. Lấy installation theo `team_id`.
2. Kiểm tra `api_app_id` có phải app subscription mà endpoint đang phục vụ không.
3. Lấy identity đã xác minh của installation.
4. So sánh `event.app_id`, `event.bot_id` và `event.user` với identity.
5. Nếu message do chính app tạo, ghi nhận là self-generated và dừng xử lý nghiệp vụ.

Việc kiểm tra api_app_id ở bước 2 giúp xác định event được gửi tới đúng ứng dụng. Nó không thay thế bước kiểm tra tác giả message.

## 4. Viết bộ lọc message do chính app tạo

Có thể tạo một policy riêng để nhận diện message do bot của app gửi.

Ví dụ model rút gọn:

~~~java
public record SlackEventEnvelope(
    String type,
    String teamId,
    String apiAppId,
    String eventId,
    SlackMessageEvent event
) {}

public record SlackMessageEvent(
    String type,
    String subtype,
    String user,
    String botId,
    String appId,
    String channel,
    String ts,
    String threadTs,
    String text
) {}
~~~

Đây là model ứng dụng ánh xạ từ JSON Slack; tên property thực tế có thể dùng Jackson annotations để ánh xạ snake_case sang camelCase.

Policy:

~~~java
public class OwnMessageFilter {

    public boolean isOwnMessage(
            SlackMessageEvent event,
            SlackInstallationIdentity identity
    ) {
        if (event == null || identity == null) {
            return false;
        }

        if (hasValue(event.appId())
                && identity.appId().equals(event.appId())) {
            return true;
        }

        if (hasValue(event.botId())
                && identity.botIds().contains(event.botId())) {
            return true;
        }

        return hasValue(event.user())
            && identity.botUserIds().contains(event.user());
    }

    private boolean hasValue(String value) {
        return value != null && !value.isBlank();
    }
}
~~~

Policy kiểm tra ba dấu hiệu:

- `event.appId` trùng Slack app ID của ứng dụng.
- `event.botId` thuộc tập bot ID của installation.
- `event.user` là bot user ID của installation.

Chỉ cần một dấu hiệu đã xác minh trùng khớp là đủ để đánh dấu message do ứng dụng tạo. Không yêu cầu cả ba trường đều có mặt vì payload có thể không cung cấp tất cả trong mọi trường hợp.

Trong thực tế, `bot_id` thường là dấu hiệu ổn định nhất cho `bot_message`. Nếu event có `bot_id` nhưng chưa có trong registry của installation, tra cứu hoặc đồng bộ `bots.info` theo quy trình quản lý installation; trong lúc chưa xác minh được nguồn, áp dụng chính sách bot không xác định ở mục kế tiếp thay vì coi đó là message của con người.

Trong code production, cần bảo đảm identity được lấy từ installation gắn với `team_id` của event. Không so sánh message của workspace A với bot ID cấu hình cho workspace B.

Nếu event không phải message, hãy để handler chuyên biệt khác quyết định. Không coi mọi event không có trường user là message của bot.

## 5. Không bỏ qua mọi bot message một cách vô điều kiện

Một cách đơn giản là bỏ qua tất cả message có subtype `bot_message`. Cách này có thể phù hợp với bot chỉ xử lý nội dung do con người gửi, nhưng sẽ bỏ qua cả message từ các ứng dụng tích hợp khác.

Hãy chọn policy theo mục đích:

| Policy | Hành vi | Khi phù hợp |
|---|---|---|
| Chỉ bỏ message của chính app | So sánh app ID, bot ID và bot user ID | Bot cần đọc thông báo từ một số ứng dụng khác |
| Bỏ tất cả bot message | Bỏ mọi message có bot identity/subtype bot | Chỉ xử lý yêu cầu do con người gửi |
| Allowlist bot nguồn | Chỉ xử lý message từ bot được phê duyệt | Có tích hợp bot-to-bot có chủ đích |
| Chỉ xử lý message có mention | Chỉ tiếp tục khi người dùng gọi bot | Bot dạng trợ lý trong channel |
| Chỉ xử lý loại event đã chọn | Bỏ event edit/delete hoặc loại không cần | Bot chỉ cần message mới |

Nếu cần xử lý message của một bot khác, dùng allowlist các app/bot ID được phép. Không dùng quy tắc “message không phải của tôi thì đều đáng tin cậy”.

Nếu subtype là `bot_message` nhưng payload không có ID đủ để xác minh tác giả, đừng mặc định coi đó là message của con người. Với bot chỉ phục vụ người dùng, bỏ qua bot message không xác định; với tích hợp bot-to-bot, chỉ tiếp tục khi nguồn nằm trong allowlist đã xác minh. Khi dùng Incoming Webhooks, kiểm thử event echo trong workspace thử nghiệm để xác nhận Slack trả những trường author nào cho message được tạo bằng webhook.

Cũng cần cân nhắc message từ app tích hợp có thể chứa dữ liệu không đáng tin cậy. Không thực thi lệnh, URL hoặc nội dung message như chỉ thị hệ thống chỉ vì tác giả là một bot đã được allowlist.

## 6. Lọc đúng thời điểm trong pipeline event

Bộ lọc self-message phải chạy trước khi handler thực hiện side effect như tạo incident, đăng message mới, mention người dùng hoặc phát notification tiếp theo.

Một pipeline tham khảo:

~~~text
Slack Events API / Socket Mode
            |
            v
Verify request / validate envelope
            |
            v
Resolve workspace installation
            |
            v
Check event_id idempotency
            |
            v
Classify event and author
            |
            +--> Own message --> record IGNORED_SELF
            |
            +--> Unsupported subtype --> record IGNORED_POLICY
            |
            v
Persist receipt; enqueue only PROCESS events
            |
            v
Acknowledge Slack promptly
            |
            v
Business handler
            |
            v
Side effect / Slack sender
~~~

Trên HTTP Events API, phải xác minh request signature trước khi tin cậy payload. Sau khi xác thực, lưu event hoặc ghi nhận kết quả bỏ qua đủ bền vững rồi phản hồi 2xx trong thời hạn Slack yêu cầu. Không gọi API Slack chậm, query nhiều hệ thống hoặc chạy nghiệp vụ dài trước khi ACK.

Slack yêu cầu endpoint Events API phản hồi trong khoảng 3 giây. Với event cần xử lý, ghi receipt và outbox/job trước rồi mới trả 2xx; với self-message hoặc event bị bỏ theo policy, chỉ cần ghi receipt trạng thái ignored rồi ACK, không enqueue business job. Nếu persistence lỗi và ứng dụng không thể bảo đảm đã nhận event, trả lỗi phù hợp để Slack có thể retry thay vì ACK rồi làm mất event.

Với Socket Mode, acknowledge envelope theo cơ chế SDK trong thời hạn của giao thức (thường khoảng 3 giây) trước khi xử lý nghiệp vụ dài. ACK xác nhận ứng dụng đã nhận envelope; nó không có nghĩa thông báo đã được gửi hoặc nghiệp vụ đã hoàn tất.

Nếu xử lý bất đồng bộ, worker sau ACK cần đọc event từ queue bền vững hoặc event store. Không chỉ ACK rồi giữ event trong bộ nhớ vì process restart có thể làm mất công việc.

### 6.1. Ghi nhận event bị bỏ qua

Self-generated event vẫn là event đã nhận thành công. Có thể ghi receipt với trạng thái `IGNORED_SELF` để phục vụ audit và metric.

Không cần chạy toàn bộ business handler cho event này. Chỉ lưu metadata tối thiểu như `event_id`, `team_id`, channel, author IDs, subtype, thời điểm nhận và reason code.

Không lưu nguyên message body nếu không cần cho vận hành hoặc chính sách lưu trữ không cho phép.

## 7. Chống xử lý trùng bằng event_id

Slack có thể retry delivery nếu endpoint không phản hồi thành công đúng hạn hoặc kết nối bị gián đoạn. Một event có thể được gửi lại nhiều lần.

Với HTTP Events API, Slack có thể thêm các header `X-Slack-Retry-Num` và `X-Slack-Retry-Reason` vào lần gửi lại. Ghi nhận các header này để chẩn đoán delivery, nhưng vẫn dùng `event_id` làm khóa idempotency; không tạo khóa mới chỉ vì đây là lần retry.

Dùng `event_id` ở cấp envelope làm khóa idempotency cho event delivery. Ví dụ schema:

~~~sql
CREATE TABLE slack_event_receipt (
    id BIGSERIAL PRIMARY KEY,
    event_id VARCHAR(64) NOT NULL UNIQUE,
    team_id VARCHAR(32) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    channel_id VARCHAR(32),
    author_user_id VARCHAR(32),
    author_bot_id VARCHAR(32),
    processing_status VARCHAR(24) NOT NULL,
    ignore_reason VARCHAR(64),
    received_at TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ
);
~~~

Khi nhận event:

1. Thử insert `event_id` vào receipt table.
2. Nếu unique constraint báo event đã tồn tại, coi đây là delivery trùng.
3. Nếu event mới là message của chính app, lưu `IGNORED_SELF`.
4. Nếu event cần xử lý, ghi trạng thái `RECEIVED` và tạo outbox/job trong cùng transaction.
5. ACK Slack sau khi đã ghi nhận bền vững.

Ví dụ logic repository:

~~~java
@Transactional
public EventIntakeResult accept(
        SlackEventEnvelope envelope,
        SlackInstallationIdentity identity
) {
    if (receiptRepository.existsByEventId(envelope.eventId())) {
        return EventIntakeResult.duplicate();
    }

    SlackMessageEvent event = envelope.event();

    if (event != null && ownMessageFilter.isOwnMessage(event, identity)) {
        receiptRepository.save(
            EventReceipt.ignoredSelf(envelope, event)
        );
        return EventIntakeResult.ignoredSelf();
    }

    receiptRepository.save(EventReceipt.received(envelope));

    eventOutboxRepository.save(
        EventOutboxJob.from(envelope)
    );

    return EventIntakeResult.accepted();
}
~~~

Ví dụ minh họa; khi nhiều request đồng thời, không chỉ dùng existsByEventId rồi insert vì hai transaction có thể cùng vượt qua bước kiểm tra. Unique constraint phải là trọng tài cuối cùng. Có thể dùng INSERT ... ON CONFLICT DO NOTHING trên PostgreSQL hoặc bắt duplicate-key exception trong transaction riêng phù hợp.

Ví dụ insert nguyên tử trên PostgreSQL:

~~~sql
INSERT INTO slack_event_receipt (
    event_id, team_id, event_type, processing_status, received_at
)
VALUES (
    :event_id, :team_id, :event_type, 'RECEIVED', CURRENT_TIMESTAMP
)
ON CONFLICT (event_id) DO NOTHING
RETURNING id;
~~~

Nếu câu lệnh không trả về dòng nào, event đã được ghi nhận trước đó. Với event mới, tiếp tục phân loại author và tạo outbox trong cùng transaction; nếu là self-message, cập nhật receipt thành `IGNORED_SELF` và không tạo outbox. Có thể dùng cùng một transaction để tránh race giữa insert receipt và enqueue.

Nếu event receipt và outbox nằm cùng database, ghi chúng trong một transaction để không có receipt RECEIVED mà không có job xử lý tương ứng.

### 7.1. Phân biệt event_id và message timestamp

`event_id` định danh lần phát event. `event.ts` định danh message trong channel.

Không dùng `channel + ts` thay thế `event_id` cho mọi trường hợp:

- Một message có thể tạo event mới khi được chỉnh sửa.
- Message gốc và reply có timestamp khác nhau.
- Một message có thể có nhiều loại event trong vòng đời.
- Slack retry cùng một event giữ nguyên event ID.

Nếu nghiệp vụ chỉ muốn xử lý một message một lần bất kể edit, có thể thêm khóa nghiệp vụ theo `team_id + channel_id + message_ts + action`. Nhưng đó là deduplication theo nghiệp vụ, khác với deduplication delivery bằng event_id.

## 8. Phân biệt message mới, chỉnh sửa và xóa

Events API có thể phát các event message với subtype khác nhau. Không phải event nào cũng nên tạo thông báo mới.

Một số trường hợp:

| Event/subtype | Ý nghĩa | Cách xử lý gợi ý |
|---|---|---|
| Message mới không có subtype | Message mới thông thường | Có thể xử lý nếu từ user phù hợp |
| `bot_message` | Message do bot tạo | Áp dụng self-filter hoặc bot policy |
| `message_changed` | Message được chỉnh sửa | Chỉ xử lý nếu nghiệp vụ cần nội dung mới |
| `message_deleted` | Message bị xóa | Không coi là yêu cầu mới |
| `thread_broadcast` | Reply được broadcast ra channel | Kiểm tra author và thread policy |
| `file_share` | Message có chia sẻ file | Kiểm tra loại file và policy riêng |

Không bỏ mọi subtype. Nếu bot hỗ trợ cập nhật lệnh sau khi người dùng sửa message, `message_changed` có thể cần xử lý. Nhưng phải dùng logic riêng để tránh lặp hành động do một lần edit.

Với `message_changed`, event có thể chứa object `message` và `previous_message`; tác giả thực tế nằm trong object message phù hợp. Đừng chỉ đọc `event.user` ở cấp ngoài rồi giả định đó là tác giả của nội dung mới.

Với `message_deleted`, message gốc có thể không còn đầy đủ text. Handler nên thực hiện hành động xóa/đồng bộ nếu có yêu cầu, không tạo một notification phản hồi như thể người dùng vừa gửi nội dung mới.

## 9. Ngăn vòng lặp giữa nhiều bot

Giả sử app A và app B cùng đọc channel:

~~~text
Human message
     |
     v
App A replies
     |
     v
App B sees A's message and replies
     |
     v
App A sees B's message and replies
     |
     +----> Loop between apps
~~~

Có ba cách kiểm soát:

1. **Chỉ xử lý message của con người**: bỏ message có bot_id hoặc app_id, phù hợp khi bot không cần tích hợp với bot khác.
2. **Allowlist nguồn bot**: chỉ xử lý các app ID/bot ID đã được phê duyệt và có hợp đồng event rõ ràng.
3. **Causal marker và hop limit**: khi nhiều app cần trao đổi có chủ đích, mang theo nguồn gốc sự kiện và số hop để ngăn một event quay vòng.

Nếu dùng metadata do ứng dụng kiểm soát trong message được gửi qua Web API và phiên bản SDK hỗ trợ, có thể gắn thông tin như:

~~~json
{
  "event_type": "support_notification",
  "event_payload": {
    "origin_app": "support-notifier",
    "notification_id": "ntf-01JXYZ123",
    "origin_event_id": "Ev01ABCDEF",
    "schema_version": 1
  }
}
~~~

Metadata chỉ là dấu hiệu bổ sung. Vẫn cần kiểm tra app/bot/user identity và event ID. Không giả định metadata được hỗ trợ hoặc được trả lại giống nhau ở mọi transport; xác minh hành vi thực tế với Web API, Incoming Webhooks và phiên bản SDK đang dùng.

Không đưa token, webhook URL, dữ liệu cá nhân hoặc nội dung nhạy cảm vào metadata. Nếu không thể truyền metadata qua transport, dùng allowlist nguồn và chỉ xử lý event của con người là lựa chọn an toàn hơn.

Không tạo một hop counter chỉ nằm trong text mà người dùng có thể sửa rồi tin tưởng tuyệt đối. Marker phải được xác thực hoặc chỉ được dùng như tín hiệu phụ, không phải cơ chế authorization.

## 10. Xử lý Socket Mode đúng cách

Socket Mode chuyển event qua WebSocket thay vì yêu cầu public HTTP Request URL. Mỗi envelope có `envelope_id` để ứng dụng xác nhận đã nhận message.

Luồng khái quát:

~~~text
Slack Socket Mode
       |
       v
WebSocket envelope
       |
       v
Read envelope_id and payload
       |
       v
Validate app/workspace/event
       |
       v
Persist or classify event
       |
       v
ACK envelope_id promptly
       |
       v
Async event processing
       |
       +--> self-generated --> ignored
       |
       +--> user event --> business handler
~~~

Một số nguyên tắc:

- ACK đúng envelope theo API/SDK đang dùng.
- Không chờ handler hoàn tất mới ACK nếu handler có thể kéo dài.
- Persist event trước ACK nếu cần bảo đảm xử lý sau restart.
- Nếu event trùng, ACK nhưng không thực hiện side effect lần nữa.
- Nếu event do chính app tạo, ACK và ghi nhận `IGNORED_SELF`.
- Nếu payload không hợp lệ, ghi nhận lỗi và xử lý theo chính sách thay vì để envelope bị treo.

ACK Socket Mode không thay thế idempotency. Slack có thể gửi lại hoặc kết nối có thể ngắt ở thời điểm không chắc chắn; event receipt vẫn cần `event_id`.

Không tự viết WebSocket protocol nếu Java Slack SDK hoặc Bolt SDK đã quản lý kết nối, envelope và ACK. Dùng abstraction của SDK nhưng vẫn giữ event filter và idempotency ở tầng ứng dụng.

## 11. Xác thực Events API HTTP trước khi lọc message

Với HTTP Events API, endpoint cần xác minh chữ ký Slack bằng Signing Secret trước khi xử lý nội dung. Quy trình thông thường:

1. Đọc raw request body đúng nguyên bản.
2. Lấy `X-Slack-Request-Timestamp` và `X-Slack-Signature`.
3. Kiểm tra timestamp nằm trong cửa sổ cho phép để giảm replay.
4. Tạo HMAC SHA-256 theo quy tắc Slack.
5. So sánh chữ ký theo cách constant-time.
6. Chỉ sau khi xác minh mới parse và tin cậy event.
7. Lưu receipt hoặc kết quả ignore.
8. Trả 2xx nhanh chóng.

Không dùng `event.user`, `bot_id` hoặc `app_id` từ request chưa xác minh để quyết định quyền hoặc thực hiện side effect.

Không ghi Signing Secret hoặc signature đầy đủ vào log. Khi request signature sai, từ chối request và ghi metric an toàn.

Nếu dùng Slack Bolt cho Java, ưu tiên middleware/request verification mà thư viện cung cấp theo phiên bản đang triển khai. Không tự bỏ qua signature verification chỉ vì endpoint nằm sau API gateway hoặc mạng nội bộ.

## 12. Ví dụ handler Java/Spring

Tách việc phân loại event khỏi business handler để mọi loại event đi qua cùng một chính sách.

Ví dụ:

~~~java
public enum EventDisposition {
    PROCESS,
    IGNORE_SELF,
    IGNORE_UNSUPPORTED,
    DUPLICATE
}
~~~

Bộ phân loại:

~~~java
public class SlackEventClassifier {
    private final OwnMessageFilter ownMessageFilter;

    public SlackEventClassifier(OwnMessageFilter ownMessageFilter) {
        this.ownMessageFilter = ownMessageFilter;
    }

    public EventDisposition classify(
            SlackEventEnvelope envelope,
            SlackInstallationIdentity identity
    ) {
        if (envelope == null || envelope.event() == null) {
            return EventDisposition.IGNORE_UNSUPPORTED;
        }

        SlackMessageEvent event = envelope.event();

        if (!"message".equals(event.type())) {
            return EventDisposition.IGNORE_UNSUPPORTED;
        }

        if (ownMessageFilter.isOwnMessage(event, identity)) {
            return EventDisposition.IGNORE_SELF;
        }

        if ("message_deleted".equals(event.subtype())) {
            return EventDisposition.IGNORE_UNSUPPORTED;
        }

        return EventDisposition.PROCESS;
    }
}
~~~

Classifier trên là ví dụ tối giản. Với `message_changed`, cần đọc tác giả và nội dung từ object message mới theo schema event; không áp dụng trực tiếp model rút gọn này nếu adapter chưa ánh xạ đúng.

Ingress service:

~~~java
public EventIntakeResult handleVerifiedEvent(
        SlackEventEnvelope envelope
) {
    SlackInstallationIdentity identity =
        installations.findByTeamId(envelope.teamId())
            .orElseThrow(UnknownInstallationException::new);

    if (!identity.appId().equals(envelope.apiAppId())) {
        throw new InvalidSlackAppException();
    }

    EventDisposition disposition =
        classifier.classify(envelope, identity);

    return eventIntakeService.persistAndRoute(
        envelope,
        disposition
    );
}
~~~

UnknownInstallationException, InvalidSlackAppException, EventIntakeService và các repository là thành phần do ứng dụng định nghĩa. Phần xác minh chữ ký HTTP phải chạy trước method này; với Socket Mode, validate app/workspace và envelope theo quy tắc của SDK trước khi gọi.

Service lưu event nên bảo đảm:

- `event_id` duy nhất.
- `IGNORE_SELF` được ghi nhận mà không tạo business job.
- `DUPLICATE` không chạy lại handler.
- `PROCESS` ghi event và outbox job nguyên tử.
- ACK chỉ sau khi event đã được lưu hoặc đã xác định chắc chắn là duplicate/ignored.

## 13. Chống lặp ở tầng nghiệp vụ

Lọc own-message ngăn bot phản hồi message do chính nó tạo, nhưng vẫn cần idempotency ở business handler.

Ví dụ một user gửi message yêu cầu “tạo incident”. Slack có thể retry cùng event. Nếu chỉ self-filter mà không dedupe event, handler có thể tạo hai incident.

Dùng idempotency key:

~~~text
slack-event:{team_id}:{event_id}
~~~

Nếu nghiệp vụ chỉ cho phép một action trên cùng message:

~~~text
slack-action:{team_id}:{channel_id}:{message_ts}:{action_type}
~~~

Hai khóa phục vụ mục đích khác nhau:

- Event key ngăn một event delivery được xử lý nhiều lần.
- Business action key ngăn nhiều event khác nhau tạo cùng một hành động nghiệp vụ nếu policy yêu cầu.

Không dùng một khóa quá rộng như channel_id + user_id vì người dùng có thể gửi nhiều message hợp lệ trong cùng channel.

Nếu handler tạo notification, lưu `origin_event_id` trong notification job để có thể truy ngược nguồn. Khi message do bot tạo quay lại, self-filter dừng ngay; origin ID giúp audit chuỗi xử lý và phát hiện vòng lặp giữa nhiều service.

## 14. Logging và metrics để phát hiện loop

Không phải vòng lặp nào cũng được phát hiện bởi một lần so sánh bot ID. Có thể có lỗi cấu hình identity, app trung gian hoặc business loop giữa nhiều dịch vụ.

Metric gợi ý:

| Metric | Mục đích |
|---|---|
| `slack_events_received_total` | Tổng số event nhận được |
| `slack_events_duplicate_total` | Event delivery trùng |
| `slack_events_ignored_self_total` | Message do chính app tạo |
| `slack_events_ignored_bot_total` | Message bot bị bỏ theo policy |
| `slack_events_processed_total` | Event được xử lý nghiệp vụ |
| `slack_events_ack_latency_seconds` | Thời gian từ nhận tới ACK |
| `slack_events_retry_total` | Số lần Slack retry delivery |
| `slack_event_queue_age_seconds` | Tuổi event chờ xử lý |
| `slack_notification_per_origin_event_total` | Số notification tạo từ một event nguồn |

Có thể đặt cảnh báo nếu một `origin_event_id` tạo ra nhiều notification vượt ngưỡng hợp lý hoặc nếu tỷ lệ self-message tăng bất thường.

Log an toàn nên có:

- `event_id`.
- `team_id`/workspace ID.
- `channel_id`.
- `event.type` và `subtype`.
- `user`, `bot_id`, `app_id` nếu có.
- `disposition` và reason code.
- `origin_event_id`/`notification_id` nếu có.
- Thời gian ACK và thời gian xử lý.

Không log bot token, Signing Secret, webhook URL hoặc toàn bộ message body nếu có thể chứa dữ liệu nhạy cảm. Dùng correlation ID để nối log ingress, worker và sender.

## 15. Kiểm thử bộ lọc và vòng đời event

Nên kiểm thử riêng policy identity, idempotency, ingress và business handler.

| Tình huống | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Message do bot hiện tại gửi | `event.bot_id` thuộc installation | `IGNORE_SELF` |
| Message do app hiện tại gửi | `event.app_id` trùng app ID | `IGNORE_SELF` |
| Message từ bot user hiện tại | `event.user` thuộc bot user IDs | `IGNORE_SELF` |
| Message do con người gửi | User ID không thuộc bot identity | Có thể `PROCESS` |
| Message từ bot khác | Bot ID không thuộc app hiện tại | Theo bot policy/allowlist |
| `api_app_id` trùng app nhận event | Envelope hợp lệ | Không kết luận đó là message của app |
| Cùng event_id được retry | Receipt đã tồn tại | `DUPLICATE`, không chạy side effect |
| Cùng message được edit | Event subtype `message_changed` | Chạy edit policy, không coi là message mới |
| Message trong thread do bot gửi | `thread_ts` có giá trị, author là bot hiện tại | `IGNORE_SELF` |
| Message từ workspace khác | Team ID khác installation | Resolve identity riêng hoặc từ chối |
| HTTP signature sai | Signature không khớp | Từ chối trước business handler |
| Socket Mode envelope trùng | Event ID đã có receipt | ACK và bỏ xử lý trùng |
| Worker crash sau khi lưu receipt | Event đã có outbox/job | Tiếp tục xử lý sau restart |
| Nhiều bot phản hồi qua lại | Bot ID không nằm trong allowlist | Bỏ hoặc chặn theo policy |

Ví dụ unit test:

~~~java
@Test
void ignoresMessageFromOwnBot() {
    SlackMessageEvent event = new SlackMessageEvent(
        "message",
        "bot_message",
        "U012BOTUSER",
        "B012OURBOT",
        "A012OURAPP",
        "C012SUPPORT",
        "1765600000.000100",
        null,
        "Notification sent"
    );

    SlackInstallationIdentity identity =
        new SlackInstallationIdentity(
            "T012ABCDEF",
            "A012OURAPP",
            Set.of("B012OURBOT"),
            Set.of("U012BOTUSER")
        );

    assertThat(filter.isOwnMessage(event, identity)).isTrue();
}
~~~

Một test quan trọng khác là bảo đảm message của người dùng không bị loại chỉ vì envelope `api_app_id` là app của chính ứng dụng:

~~~java
@Test
void apiAppIdDoesNotMeanMessageWasAuthoredByTheApp() {
    SlackMessageEvent event = new SlackMessageEvent(
        "message",
        null,
        "U045HUMAN",
        null,
        null,
        "C012SUPPORT",
        "1765600001.000200",
        null,
        "Please investigate payment-api"
    );

    SlackInstallationIdentity identity =
        new SlackInstallationIdentity(
            "T012ABCDEF",
            "A012OURAPP",
            Set.of("B012OURBOT"),
            Set.of("U012BOTUSER")
        );

    assertThat(filter.isOwnMessage(event, identity)).isFalse();
}
~~~

Các tên model và test framework là ví dụ. Bổ sung test cho subtype thực tế mà ứng dụng đăng ký và event payload đã nhận từ workspace thử nghiệm.

## 16. Các lỗi triển khai thường gặp

| Cách làm | Hệ quả | Cách sửa |
|---|---|---|
| So sánh envelope `api_app_id` để nhận diện tác giả | Bỏ nhầm message của người dùng | Kiểm tra `event.app_id`, `bot_id`, `user` |
| Dựa vào tên hiển thị bot | Tên đổi hoặc trùng gây lọc sai | Dùng ID Slack |
| Bỏ tất cả message có subtype bot | Mất event từ integration hợp lệ | Dùng own identity hoặc allowlist |
| Chỉ lọc bot message trong channel, quên thread | Bot có thể tự phản hồi trong thread | Áp dụng filter cho mọi message event |
| ACK sau khi gọi Slack API | Quá thời hạn ACK, Slack retry | Persist/ignore rồi ACK nhanh |
| ACK trước khi lưu event | Có thể mất event khi process restart | Ghi bền vững trước ACK |
| Không dedupe `event_id` | Retry tạo side effect trùng | Unique constraint và receipt |
| Dùng `channel + ts` thay `event_id` cho delivery | Nhầm event edit/reply với retry | Dùng event ID cho delivery dedupe |
| Chỉ lọc message tự gửi nhưng không lọc bot khác | Có thể xảy ra bot-to-bot loop | Bot policy/allowlist/causal marker |
| Chỉ dựa vào metadata | Transport hoặc event có thể không trả marker như dự kiến | Kết hợp identity, event ID và kiểm thử |
| Log toàn bộ payload | Có thể lộ nội dung riêng tư hoặc secret | Log metadata cần thiết và reason code |

## 17. Checklist trước khi bật message event handler

- [ ] Đã phân biệt `api_app_id` của app nhận event với `event.app_id` của tác giả.
- [ ] Đã lưu bot ID và bot user ID theo workspace/installation.
- [ ] Bộ lọc kiểm tra `event.app_id`, `event.bot_id` và `event.user`.
- [ ] Self-filter chạy trước business side effect.
- [ ] Message trong thread cũng được áp dụng self-filter.
- [ ] Có policy rõ ràng cho message từ bot khác.
- [ ] Event `message_changed` và `message_deleted` có handler/policy riêng.
- [ ] `event_id` có unique constraint để chống retry trùng.
- [ ] HTTP Events API signature được xác minh trước khi xử lý.
- [ ] HTTP endpoint ACK đúng hạn sau khi persist/ignore.
- [ ] Socket Mode ACK đúng envelope theo SDK.
- [ ] Event và outbox được lưu bền vững trước ACK khi cần.
- [ ] Log có reason code nhưng không chứa credential hoặc message body nhạy cảm.
- [ ] Có metric theo dõi self-message, duplicate, ACK latency và queue age.
- [ ] Đã kiểm thử với user message, own bot message, bot khác và thread reply.

## 18. Nguyên tắc áp dụng

Để tránh ứng dụng xử lý chính message do mình gửi, hãy xác định tác giả từ các trường của message event: `app_id`, `bot_id` và `user`, đối chiếu với identity đã lưu theo đúng workspace. Không nhầm `api_app_id` ở envelope với app tạo message; trường đó biểu thị ứng dụng đang nhận event.

Đặt self-filter trước business handler, nhưng vẫn ACK event hợp lệ và ghi nhận trạng thái `IGNORED_SELF`. Dùng `event_id` cùng unique constraint để chống retry trùng; xử lý riêng message mới, edit, delete và thread reply. Với bot khác, chọn chính sách allowlist hoặc chỉ nhận message từ con người theo nhu cầu sản phẩm.

HTTP Events API cần xác minh chữ ký và ACK nhanh; Socket Mode cần ACK envelope theo SDK. Lưu event/outbox bền vững trước khi ACK nếu cần tiếp tục xử lý sau restart. Kết hợp identity filter, idempotency, causal tracking và metrics để ngăn vòng lặp tự phản hồi cũng như vòng lặp giữa nhiều ứng dụng.

## 19. Tài liệu tham khảo chính thức

- [Slack Events API](https://docs.slack.dev/apis/events-api/)
- [Events API request URLs and retries](https://docs.slack.dev/apis/events-api/using-http-request-urls/)
- [Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Message event](https://docs.slack.dev/reference/events/message/)
- [bot_message subtype](https://docs.slack.dev/reference/events/message/bot_message/)
- [Slack message object](https://docs.slack.dev/reference/objects/message/)
- [bots.info](https://docs.slack.dev/reference/methods/bots.info/)
- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
