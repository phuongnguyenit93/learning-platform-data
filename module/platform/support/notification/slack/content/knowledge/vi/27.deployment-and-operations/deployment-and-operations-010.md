# Quy trình đổi channel, thay webhook, xoay token và rollback cấu hình

Thay đổi đích nhận hoặc credential của Slack notification là thay đổi vận hành có thể làm mất cảnh báo, gửi nhầm channel hoặc khiến worker retry liên tục. Hãy triển khai theo một quy trình có phiên bản: xác định cấu hình hiện tại, chuẩn bị đích và credential mới, kiểm tra trước khi kích hoạt, chuyển traffic có kiểm soát, theo dõi kết quả rồi mới thu hồi cấu hình cũ. Nếu phát sinh lỗi, rollback về phiên bản trước khi credential cũ bị thu hồi.

Trong ứng dụng Java/Spring, cấu hình đích gửi và secret nên được quản lý tách biệt. Cấu hình mô tả channel, transport, priority và secret reference; secret manager lưu webhook URL hoặc token thực tế. Mỗi lần thay đổi tạo một config version bất biến để worker đang xử lý có thể hoàn tất bằng snapshot đã claim, còn worker mới dùng phiên bản đang active.

## 1. Phạm vi thay đổi cần phân biệt

Một yêu cầu “đổi channel Slack” có thể là một trong nhiều thay đổi khác nhau:

| Thay đổi | Thành phần thay đổi | Điều cần kiểm tra |
|---|---|---|
| Đổi channel đích của Web API | Channel ID trong routing config | Bot có quyền truy cập và gửi vào channel mới |
| Đổi channel của Incoming Webhook | Webhook URL mới gắn với channel mới | Tạo webhook mới và xác minh channel được gắn |
| Thay webhook URL do lộ secret | Secret value/secret version | Vô hiệu hóa hoặc thu hồi webhook cũ theo cơ chế Slack hỗ trợ |
| Xoay bot token | Bot access token, có thể kèm refresh token | Scope, installation, workspace và quy trình OAuth |
| Xoay app-level token | Token dùng cho Socket Mode hoặc app-level API | Scope connections:write và connection đang chạy |
| Xoay signing secret | Secret xác minh inbound HTTP request | Mọi instance phải dùng đúng secret trong thời gian chuyển đổi |
| Đổi thread routing | Channel ID và thread_ts/parent message mapping | Parent message còn tồn tại và thuộc đúng channel |

Không dùng từ “token” chung chung trong ticket triển khai. Ghi rõ loại credential, Slack app, workspace/installation, môi trường, service account sở hữu và thành phần đang sử dụng nó.

## 2. Channel ID, channel name và quyền truy cập

Trong cấu hình routing, ưu tiên dùng **channel ID** thay cho channel name. Tên channel có thể đổi; ID giúp ứng dụng xác định đúng conversation khi gọi Web API. Channel name vẫn hữu ích cho tài liệu vận hành và hiển thị, nhưng không nên là định danh duy nhất để gửi message.

Trước khi chuyển sang channel mới, xác minh:

- Channel thuộc đúng workspace và đúng môi trường.
- Channel ID được lấy từ Slack workspace/app đã xác thực.
- Bot user đã được mời vào channel nếu channel yêu cầu membership.
- Bot token có scope cần thiết, thường gồm **chat:write** cho thao tác gửi.
- Channel private có quyền truy cập phù hợp; không suy ra quyền chỉ từ việc biết channel ID.
- Channel không bị archived và không bị policy nội bộ chặn.
- Owner của channel biết thời điểm chuyển đổi và mục đích của thông báo.

Không tự động tạo channel hoặc tự mời bot vào channel trong quy trình đổi routing nếu quyền quản trị chưa được cấp. Việc tạo/mời cần được thực hiện bởi người có quyền trong workspace và được ghi vào change record.

## 3. Incoming Webhook gắn với channel như thế nào?

Incoming Webhook URL được cấp cho một Slack app installation và gắn với một conversation đích. URL này hoạt động như credential có khả năng đăng message vào channel được cấu hình. Vì vậy, thay channel thường đồng nghĩa phải provision webhook mới cho channel mới, rồi cập nhật secret reference mà sender sử dụng.

Với Incoming Webhooks:

- Không coi webhook URL là một URL API công khai có thể đổi channel bằng cách sửa path.
- Không đưa webhook URL vào file YAML, source code, ticket, chat hoặc log.
- Không giả định payload có thể ghi đè channel đích đã gắn với webhook.
- Không xóa webhook cũ trước khi webhook mới đã được kiểm tra và chuyển traffic.
- Ghi nhận channel/workspace được Slack trả về hoặc hiển thị trong lúc provision để đối chiếu với routing config.

Với Web API **chat.postMessage**, channel ID nằm trong request và được kiểm soát bởi routing config; bot token là credential xác thực. Cần kiểm tra membership và quyền gửi vào channel tương ứng. Hai transport có cách đổi đích khác nhau nên không dùng một runbook thay webhook để áp dụng nguyên xi cho Web API.

## 4. Tách routing config khỏi secret

Routing config nên chứa metadata và secret reference. Secret value chỉ được lấy tại runtime từ secret manager:

~~~yaml
slack:
  config-version: "2026-12-13.2"
  active-route: "payments-oncall"
  routes:
    payments-oncall:
      transport: incoming-webhook
      workspace-key: "prod-main"
      destination-type: channel
      channel-id: "C0123456789"
      channel-label: "payments-oncall"
      webhook-secret-ref: "secret://prod/slack/payments-oncall/webhook-v2"
      enabled: true
      priority: high
    platform-alerts:
      transport: web-api
      workspace-key: "prod-main"
      destination-type: channel
      channel-id: "C0987654321"
      channel-label: "platform-alerts"
      bot-token-secret-ref: "secret://prod/slack/platform-bot/access-v4"
      enabled: true
      priority: critical
~~~

Các giá trị secret reference chỉ là minh họa, không phải cú pháp bắt buộc của một nhà cung cấp. Adapter secret manager của ứng dụng phải phân giải reference theo môi trường và service identity.

Không lưu đồng thời secret plaintext và secret reference trong cùng file. Không dùng tên secret reference để nhúng token hoặc webhook URL. Cấu hình có thể nằm trong config repository được review; credential thực tế phải nằm trong secret store có audit và access control.

## 5. Dùng cấu hình có phiên bản và snapshot bất biến

Mỗi lần thay channel, webhook hoặc token nên tạo một config version mới. Worker claim notification cần ghi lại version đã dùng để hỗ trợ điều tra và rollback:

| Trường | Ý nghĩa |
|---|---|
| config_version | Phiên bản routing/credential reference được chọn |
| route_key | Tên route logic như payments-oncall |
| transport | incoming-webhook hoặc web-api |
| destination_id | Channel ID đã được xác minh |
| credential_version | Version của secret được resolve |
| activated_at | Thời điểm config bắt đầu có hiệu lực |
| change_id | Ticket hoặc change record liên quan |

Không ghi credential value vào outbox row. Chỉ lưu config version và route key; worker resolve secret theo version khi cần gửi. Nếu yêu cầu audit nghiêm ngặt, ghi secret version ID hoặc secret reference đã chọn, không ghi giá trị secret.

Snapshot cấu hình nên được validate đầy đủ rồi mới publish vào runtime. Với Spring, có thể dùng bean quản lý cấu hình có **AtomicReference<ValidatedSlackConfig>**; loader tạo object mới, validate xong mới thay reference. Tránh sửa từng field mutable trong khi worker khác đang đọc.

## 6. Quy trình tổng quát cho một change

Một thay đổi production nên đi qua các cổng sau:

1. **Request:** xác định lý do, phạm vi, owner, môi trường và thời gian thực hiện.
2. **Inventory:** xác định route, transport, workspace, channel ID và credential version hiện tại.
3. **Prepare:** provision channel access hoặc credential mới.
4. **Validate:** kiểm tra format, scope, destination và secret retrieval.
5. **Canary:** gửi một thông báo kiểm tra có kiểm soát.
6. **Activate:** chuyển route sang config version mới bằng thao tác atomic.
7. **Observe:** theo dõi success, error, queue age, 429 và message destination.
8. **Drain:** để các job đang chạy bằng version cũ hoàn tất hoặc xử lý theo chính sách.
9. **Retire:** thu hồi credential cũ sau khi không còn consumer nào cần nó.
10. **Close:** lưu kết quả, người phê duyệt, version cuối và kế hoạch rollback.

Không rút ngắn các bước validate/canary chỉ vì thay đổi có vẻ nhỏ. Một webhook URL sai hoặc token thiếu scope có thể làm toàn bộ notification queue chuyển sang retry.

## 7. Preflight trước khi đổi channel

Trước khi tạo hoặc chuyển route, ghi lại baseline:

| Thông tin | Ví dụ cần lưu |
|---|---|
| Slack app | App ID hoặc tên app nội bộ |
| Workspace | Workspace/installation key |
| Route key | payments-oncall |
| Transport | Incoming Webhook hoặc Web API |
| Channel hiện tại | Channel ID và label |
| Credential hiện tại | Secret reference + version |
| Traffic | Notification/minute, priority và loại message |
| Owner | Team sở hữu route và channel |
| Consumer | Pod/service/worker đang đọc route |
| Rollback | Config version trước và credential còn hiệu lực |

Xác nhận route hiện tại đang hoạt động bằng metric và log gần đây. Ghi lại pending backlog, success rate, terminal failures, 429 và oldest notification age để sau khi chuyển có thể so sánh.

Nếu queue đã có backlog hoặc Slack đang rate limit, tránh thực hiện đồng thời một thay đổi routing lớn. Chọn cửa sổ thay đổi khi lượng thông báo thấp hoặc có khả năng theo dõi sát.

## 8. Chuẩn bị channel mới

Với channel mới:

1. Xác nhận channel được tạo trong đúng workspace.
2. Xác nhận tên, mục đích, owner và audience.
3. Lấy channel ID từ Slack hoặc công cụ quản trị đáng tin cậy.
4. Xác nhận channel public/private và chính sách membership.
5. Mời bot user vào channel nếu cần.
6. Xác nhận bot có thể đăng message theo transport đã chọn.
7. Ghi channel ID và label vào config version mới.

Đừng suy ra channel ID từ channel name hoặc tự tạo ID. Đừng chỉ kiểm tra rằng channel tồn tại; quyền gửi của bot phải được kiểm tra bằng đúng app installation và bot token sẽ chạy production.

Nếu đổi từ channel cũ sang channel mới do thay đổi audience, thông báo cho owner của cả hai channel. Xác nhận message chứa dữ liệu nhạy cảm có được phép gửi tới audience mới hay không. Routing thành công về kỹ thuật vẫn có thể là lỗi bảo mật nếu gửi dữ liệu tới sai nhóm người.

## 9. Provision webhook mới cho channel mới

Với Incoming Webhook, quy trình tạo URL mới phụ thuộc vào cách app được cài và quản lý. Thực hiện qua Slack app configuration/OAuth installation flow mà tổ chức đang sử dụng:

1. Xác định đúng Slack app và workspace installation.
2. Bảo đảm Incoming Webhooks được bật và app có quyền cần thiết.
3. Thêm hoặc cấp webhook cho channel đích theo luồng Slack hỗ trợ.
4. Lấy URL mới từ luồng cài đặt/response được Slack cung cấp.
5. Xác minh channel và workspace mà webhook gắn với.
6. Lưu URL vào secret manager dưới secret name/version mới.
7. Cấp quyền đọc secret mới cho service account của notification sender.
8. Không dán URL vào ticket, terminal output hoặc log.

Nếu OAuth flow trả về metadata incoming_webhook, lưu riêng url, channel_id, channel và configuration_url theo chính sách nội bộ; chỉ URL cần được bảo vệ như secret. Metadata channel có thể dùng để đối chiếu, nhưng không thay thế kiểm tra trên workspace thực tế.

Không sửa webhook URL cũ bằng cách nối channel ID vào query string. Không giả định một webhook có thể chuyển channel chỉ bằng cách thay config label.

## 10. Kiểm tra webhook mới trước khi activate

Incoming Webhook không có thao tác kiểm tra quyền hoàn toàn không gây side effect như một số API đọc. Cách đáng tin cậy là gửi một message kiểm thử có kiểm soát vào channel test hoặc channel đích sau khi được owner chấp thuận.

Message canary nên:

- Có prefix dễ nhận diện như [SLACK ROUTE CANARY].
- Ghi config version và change ID không nhạy cảm.
- Không chứa dữ liệu khách hàng hoặc thông tin production nhạy cảm.
- Có nội dung cho biết route/channel dự kiến.
- Được gửi một lần, tránh retry mù nếu response timeout chưa xác định.

Sau khi gửi, người vận hành xác minh message xuất hiện đúng channel và đúng format. Nếu request timeout nhưng message có thể đã xuất hiện, kiểm tra channel trước khi gửi canary lần nữa để tránh spam.

Không dùng một message canary làm bằng chứng người nhận cuối cùng đã đọc cảnh báo. Canary chỉ xác nhận transport và destination có thể nhận message.

## 11. Chuyển channel khi dùng Web API

Với Web API, channel đích thường được chỉ định bằng channel ID trong payload chat.postMessage. Quy trình đổi route:

1. Xác nhận bot token đang dùng thuộc đúng app installation.
2. Kiểm tra token có scope chat:write.
3. Xác nhận bot user có thể truy cập channel mới.
4. Ghi channel ID mới vào config version mới.
5. Dùng API kiểm tra channel/installation phù hợp nếu cần.
6. Gửi canary qua cùng sender path và token sẽ được worker sử dụng.
7. Kích hoạt config version mới.

Nếu channel mới là public nhưng bot chưa tham gia, không mặc định bot có thể đăng message chỉ vì channel public. Nếu ứng dụng dùng chat:write.public, kiểm tra scope và policy của app; cách đơn giản và dễ kiểm soát thường là mời bot vào channel.

Với thread, routing phải có channel ID và thread_ts hợp lệ. thread_ts tham chiếu message cha trong channel; không mang thread_ts của channel cũ sang channel mới. Nếu đổi channel, tạo hoặc xác định parent message mới rồi cập nhật mapping thread theo đúng conversation.

## 12. Quy trình thay webhook URL do rotation hoặc nghi ngờ lộ

Thay webhook URL có hai tình huống:

- **Rotation định kỳ:** URL cũ chưa bị lộ, thay mới theo lịch quản trị credential.
- **Emergency rotation:** URL có dấu hiệu lộ, xuất hiện trong log/ticket hoặc bị sử dụng trái phép.

Với rotation định kỳ, có thể chạy song song hai version trong thời gian ngắn để chuyển traffic có kiểm soát. Với sự cố lộ secret, ưu tiên vô hiệu hóa credential bị lộ theo cơ chế Slack hỗ trợ và chấp nhận một khoảng gián đoạn được kiểm soát nếu cần.

Quy trình rotation định kỳ:

1. Provision webhook URL mới cho đúng app/workspace/channel.
2. Lưu URL mới trong secret manager với version mới.
3. Xác minh service account đọc được secret mới.
4. Gửi canary qua secret version mới.
5. Tạo config version mới trỏ tới secret reference mới.
6. Activate route mới.
7. Theo dõi delivery và xác nhận worker mới resolve đúng secret version.
8. Chờ job đang chạy bằng config cũ hoàn tất hoặc hết lease.
9. Thu hồi/vô hiệu hóa webhook cũ theo khả năng quản trị Slack.
10. Đánh dấu change hoàn tất và lưu bằng chứng.

Không xóa secret cũ khỏi secret manager trước khi xác nhận không còn worker, pod hoặc rollback path nào cần nó. Có thể disable access trước, sau đó destroy theo retention policy sau khi rollback window kết thúc.

## 13. Xoay bot token khi dùng Web API

Bot token (xoxb-) được cấp cho app installation và dùng để gọi Web API theo scope đã cấp. Khi xoay token, phải giữ đúng app, workspace và installation context. Token có thể bị thu hồi, thiếu scope hoặc thuộc installation khác; một chuỗi có prefix đúng không chứng minh token hợp lệ cho destination.

Quy trình thay bot token thủ công hoặc sau reauthorization:

1. Xác định Slack app, workspace và installation cần thay.
2. Xác nhận bot scopes cần thiết cho sender, ví dụ chat:write.
3. Thực hiện reauthorization/reinstall theo quy trình quản trị app.
4. Nhận token mới từ Slack OAuth flow.
5. Lưu token mới vào secret manager dưới version mới.
6. Kiểm tra token mới qua API xác thực phù hợp và kiểm tra workspace/team trả về.
7. Gửi canary tới channel test bằng token mới.
8. Chuyển config/installation reference sang version mới.
9. Theo dõi lỗi invalid_auth, missing_scope, not_in_channel và lỗi destination.
10. Thu hồi token cũ khi rollout hoàn tất và không còn consumer sử dụng.

Không thay token cho mọi workspace bằng một giá trị duy nhất nếu ứng dụng có nhiều installation. Mapping phải giữ quan hệ app/workspace/installation để không dùng credential sai tenant.

## 14. OAuth token rotation và refresh token

Nếu Slack app sử dụng OAuth token rotation, việc làm mới access token là một quy trình khác với reauthorization thủ công. Hệ thống thường lưu access token và refresh token; khi access token cần làm mới, gọi OAuth token endpoint với refresh token hiện tại và nhận bộ token mới.

Các nguyên tắc:

- Dùng refresh token của đúng installation.
- Chỉ một process được làm mới token cho một installation tại một thời điểm; dùng distributed lock hoặc optimistic versioning.
- Lưu access token mới và refresh token mới một cách nguyên tử.
- Sau khi refresh thành công, dùng refresh token mới cho lần tiếp theo; không tiếp tục dùng token đã được thay thế.
- Không để hai pod đồng thời refresh cùng một refresh token.
- Nếu refresh thất bại do credential hết hiệu lực hoặc bị thu hồi, chuyển installation sang trạng thái cần reauthorization và báo owner.
- Không log request body OAuth, access token, refresh token hoặc response chứa token.

Ví dụ luồng khái niệm:

~~~text
Installation token record version 8
  access_token_ref  -> secret/access-v8
  refresh_token_ref -> secret/refresh-v8

Acquire refresh lock for installation
  call oauth.v2.access with refresh token v8
  receive access token v9 + refresh token v9
  write both new secrets
  atomically update installation record to version 9
Release refresh lock
~~~

Nếu chỉ ghi access token mới mà mất refresh token mới, lần refresh sau có thể thất bại. Nếu cập nhật database trước khi secret mới được lưu thành công, record có thể trỏ tới secret không tồn tại. Hãy chuẩn bị secret versions trước, rồi cập nhật pointer/installation record trong transaction hoặc một bước atomic phù hợp.

Thời hạn và điều kiện hiệu lực của token phụ thuộc cấu hình Slack app và chính sách OAuth hiện hành. Đọc response thực tế và tài liệu Slack cho token rotation của app; không hard-code một khoảng thời gian hoặc giả định refresh token có thể tái sử dụng.

## 15. Xoay app-level token và signing secret

App-level token (xapp-) có thể được dùng để mở Socket Mode connection; nó không thay bot token dùng cho chat.postMessage. Khi thay app-level token:

1. Xác nhận app-level token mới có scope cần thiết như connections:write.
2. Lưu token mới trong secret manager.
3. Cập nhật Socket Mode connection manager để mở connection mới bằng token mới.
4. Chờ connection mới nhận hello và xác nhận healthy.
5. Drain/đóng connection cũ theo giới hạn connection của Slack.
6. Thu hồi token cũ sau khi connection mới ổn định.

Signing secret dùng để xác minh request HTTP từ Slack. Khi xoay signing secret, tất cả ingress instance phải chuyển sang secret mới đồng bộ. Nếu quy trình Slack/app không hỗ trợ giai đoạn overlap hai secret, lên lịch cutover rõ ràng và tránh rollout nửa cũ nửa mới khiến cùng một request được pod này chấp nhận nhưng pod khác từ chối.

Nếu triển khai verifier hỗ trợ overlap trong giai đoạn chuyển đổi, chỉ cho phép tập secret cũ/mới đã được cấu hình từ server và giới hạn thời gian overlap. Sau cutover, bỏ secret cũ. Không lấy secret candidate từ request body/header.

## 16. Kích hoạt config version một cách atomic trong Spring

Đọc config mới vào object riêng, kiểm tra tất cả route, secret reference, transport và destination trước khi publish. Một ví dụ cấu trúc:

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.stereotype.Component;

@Component
public class SlackRouteConfigProvider {
    private final AtomicReference<ValidatedSlackConfig> active =
        new AtomicReference<>();

    public ValidatedSlackConfig current() {
        ValidatedSlackConfig config = active.get();
        if (config == null) {
            throw new IllegalStateException("Slack routing is not initialized");
        }
        return config;
    }

    public void activate(ValidatedSlackConfig candidate) {
        candidate.validate();
        active.set(candidate);
    }
}
~~~

ValidatedSlackConfig là immutable object do ứng dụng định nghĩa. Việc load file, lấy secret metadata và validate phải hoàn tất trước activate. Nếu validation thất bại, giữ config đang active và phát alert; không publish một phần config.

Worker nên lấy một snapshot config ở đầu attempt và ghi config version vào attempt record. Nếu route thay đổi giữa lúc worker đang gửi, attempt hiện tại vẫn có thể hoàn tất với snapshot đã claim. Worker tiếp theo dùng version mới.

Không mutate Map hoặc nested properties đang được nhiều thread dùng. Không reload file bằng cách cập nhật từng key rồi để worker đọc một cấu hình nửa cũ nửa mới.

## 17. Canary và gradual rollout

Với hệ thống có nhiều pod hoặc nhiều route, có thể triển khai config mới theo canary:

1. Nạp secret/config version mới vào một instance hoặc một nhóm nhỏ.
2. Chạy config validation và smoke test.
3. Chuyển một route test hoặc một tỷ lệ nhỏ notification không critical.
4. Quan sát response, channel đích, rate limit, latency và queue age.
5. Tăng dần phạm vi theo từng bước có checkpoint.
6. Chuyển toàn bộ route khi các chỉ số đạt tiêu chí.

Không chia tỷ lệ traffic bằng random nếu thông báo critical có thể bị gửi sang channel chưa được phê duyệt. Với routing, canary nên dựa trên route hoặc loại notification được chọn rõ ràng, không dựa vào việc gửi ngẫu nhiên một phần cảnh báo quan trọng.

Không gửi đồng thời cả channel cũ và mới cho toàn bộ traffic để “chắc chắn không mất”. Dual-send có thể tạo duplicate, làm lộ thông tin cho audience không còn phù hợp và gây nhiễu. Chỉ dual-send cho canary được phê duyệt, có nội dung test rõ ràng và có giới hạn thời gian.

## 18. Drain job đang chạy bằng config cũ

Khi config version mới được kích hoạt, có thể vẫn còn worker đang xử lý job đã claim bằng version cũ. Cần một chính sách rõ ràng:

- **Snapshot per attempt:** attempt đã bắt đầu tiếp tục dùng config version cũ; job mới dùng version mới.
- **Re-evaluate before send:** worker kiểm tra route hiện tại ngay trước HTTP request; nếu version đã đổi, release lease và claim lại theo config mới.
- **Force drain:** dừng nhận job mới, đợi attempt in-flight hoàn tất rồi chuyển config.

Với thay channel hoặc webhook, snapshot per attempt thường dễ audit và tránh đổi đích giữa chừng. Tuy nhiên, nếu destination cũ cần ngừng ngay do lộ credential hoặc sai audience, cần dừng worker, revoke credential và xử lý các job đang in-flight theo quy trình incident.

Không đổi destination sau khi HTTP request đã bắt đầu rồi ghi kết quả như thể request được gửi tới destination mới. Attempt record phải phản ánh chính xác route và credential version đã được sử dụng.

## 19. Tiêu chí theo dõi sau cutover

So sánh với baseline trước change:

| Chỉ số | Điều cần xác nhận |
|---|---|
| Sent/accepted rate | Không giảm bất thường |
| Terminal failure rate | Không tăng do auth, scope hoặc destination |
| HTTP 429 | Không tăng bất thường do rollout tạo burst |
| Timeout/unknown | Không tăng đột biến |
| Pending backlog | Không tăng kéo dài |
| Oldest notification age | Vẫn trong SLA |
| Destination mismatch | Không có message đi nhầm channel |
| Secret resolution failures | Không có instance thiếu quyền đọc secret mới |
| Config version distribution | Các instance đã hội tụ về version mong muốn |
| OAuth refresh failures | Không có installation bị mắc ở token cũ |

Kiểm tra log/trace theo change ID và config version. Không cần log nội dung đầy đủ của message hoặc token để xác minh cutover; dùng route key, destination ID, attempt ID nội bộ và response category.

Giữ canary channel và test workflow tách khỏi production alert stream để không làm nhiễu người nhận.

## 20. Điều kiện rollback

Rollback khi một trong các điều kiện đã định trước xảy ra:

- Tỷ lệ gửi thành công giảm dưới ngưỡng trong khoảng quan sát.
- Lỗi invalid_auth, missing_scope, not_in_channel hoặc lỗi webhook tăng rõ rệt.
- Canary xuất hiện ở channel sai hoặc workspace sai.
- Queue age vượt SLA và backlog tiếp tục tăng.
- Secret manager không phân giải được credential mới ở một hay nhiều instance.
- Config version không hội tụ hoặc runtime có route không hợp lệ.
- Nội dung cảnh báo bị gửi tới audience không được phép.

Với lỗi sai audience hoặc credential bị lộ, ưu tiên dừng gửi theo route bị ảnh hưởng và thực hiện incident response. Không tiếp tục canary để thu thập thêm dữ liệu nếu mỗi message có thể làm lộ thông tin.

Trước change, phải xác nhận rollback version có thể dùng được: config cũ còn lưu, secret cũ chưa bị thu hồi (nếu rollback cần dùng), channel cũ vẫn tồn tại và bot còn quyền truy cập.

## 21. Rollback channel hoặc webhook

Nếu channel mới không nhận message:

1. Dừng rollout và ngăn worker mới claim theo config version lỗi.
2. Chuyển active config pointer về version trước.
3. Xác nhận các instance đã load lại version cũ.
4. Kiểm tra channel cũ và secret reference cũ còn hợp lệ.
5. Gửi một canary duy nhất nếu chính sách cho phép.
6. Theo dõi queue backlog và xử lý các job đã claim bằng version lỗi.
7. Đối soát message có thể đã được gửi ở channel mới trước rollback.

Không tự động gửi lại toàn bộ job đã gửi thành công vào channel mới khi rollback. Điều đó có thể tạo duplicate. Chỉ redrive job có kết quả xác định chưa gửi hoặc đã được phê duyệt gửi lại; job timeout/unknown cần được đối soát trước.

Nếu webhook cũ đã bị thu hồi, rollback config về secret reference cũ sẽ không khôi phục khả năng gửi. Khi đó phải provision webhook khác hoặc dùng Web API route tạm thời đã được kiểm tra. Rollback cấu hình và rollback credential là hai việc riêng.

## 22. Rollback token hoặc OAuth installation

Nếu token mới thiếu scope hoặc thuộc sai workspace:

1. Dừng activate token version mới.
2. Chuyển installation pointer về token version trước nếu token cũ còn hiệu lực.
3. Xác nhận token cũ thuộc đúng workspace/team bằng API phù hợp.
4. Kiểm tra worker không còn giữ token mới trong cache.
5. Revoke token mới nếu đã phát hành nhầm và có cơ chế thu hồi.
6. Sửa scope/installation rồi lặp lại quy trình validate.

Với OAuth token rotation, refresh token cũ có thể đã bị thay thế khi refresh thành công. Không giả định rollback bằng cách khôi phục refresh token cũ sẽ hoạt động. Nếu token pair mới bị mất hoặc không thể dùng, thực hiện reauthorization theo Slack OAuth flow để cấp một bộ token hợp lệ mới.

Khi rollback, không ghi token value vào config repository. Chỉ chuyển secret reference/installation version đã được xác minh.

## 23. Rollback config trong Java/Spring

Config store nên giữ lịch sử các version đã validate. Rollback là thao tác chọn lại một version bất biến, không sửa ngược object hiện tại:

~~~java
public void rollbackTo(String version) {
    ValidatedSlackConfig previous = configRepository
        .loadValidatedVersion(version)
        .orElseThrow(() ->
            new IllegalArgumentException("Unknown config version")
        );

    previous.validate();
    secretResolver.verifyReferences(previous);
    routeValidator.verifyDestinations(previous);
    routeConfigProvider.activate(previous);
}
~~~

Ví dụ là pseudocode; repository, secret resolver và route validator do ứng dụng triển khai. Rollback cũng phải validate secret reference và destination hiện tại. Không activate một version chỉ vì nó từng hợp lệ nếu credential đã bị revoke hoặc channel đã archived.

Ghi một audit event gồm actor, thời điểm, version trước, version sau, change ID và lý do. Không ghi secret value hoặc toàn bộ cấu hình có thể chứa dữ liệu nhạy cảm.

## 24. Thay đổi khẩn cấp khi webhook/token bị lộ

Khi webhook URL hoặc token xuất hiện trong log, ticket, source control hoặc nơi không được phép, coi credential đó đã bị lộ:

1. Xác định loại credential và Slack app/workspace liên quan.
2. Dừng hoặc hạn chế route bị ảnh hưởng nếu có nguy cơ bị lạm dụng.
3. Dùng cơ chế Slack/app administration phù hợp để revoke/disable credential hoặc installation.
4. Provision credential mới.
5. Lưu credential mới trong secret manager.
6. Cập nhật runtime config và kiểm tra destination.
7. Kiểm tra audit log và lịch sử sử dụng credential nếu có.
8. Xóa/rotate bản sao secret trong log, ticket, repository và artifact theo quy trình incident.
9. Kiểm tra mọi pod/worker đã ngừng dùng credential cũ.
10. Ghi incident/change record và biện pháp ngăn tái diễn.

Không chờ tới kỳ rotation định kỳ nếu credential đã lộ. Nếu việc revoke làm notification gián đoạn, thông báo cho owner và dùng route dự phòng đã được phê duyệt. Không đưa webhook URL/token vào nội dung incident report.

## 25. Kiểm tra cấu hình trước khi publish

Validator nên kiểm tra tối thiểu:

- Config version có giá trị và không trùng version đã phát hành.
- Route key duy nhất, destination ID không rỗng.
- Transport được hỗ trợ.
- Incoming Webhook route có secret reference, không có plaintext URL.
- Web API route có token/installation reference và channel ID.
- Destination thuộc workspace/installation đã cấu hình.
- Priority và enabled flag hợp lệ.
- Secret reference tồn tại và service identity có quyền resolve.
- Không có route production trỏ nhầm secret namespace dev/staging.
- Thread route có parent message mapping thuộc cùng channel.
- Không có secret value trong serialized config, exception hoặc diff.

Nếu bất kỳ route critical nào không hợp lệ, từ chối publish toàn bộ config version hoặc dùng policy rõ ràng để disable đúng route. Không tự âm thầm fallback sang channel chung nếu điều đó có thể làm lộ dữ liệu.

## 26. Kiểm thử trước và sau khi triển khai

Kiểm thử nên bao phủ cả cấu hình, credential và hành vi runtime:

1. Load config version mới với secret reference hợp lệ.
2. Secret reference sai hoặc không có quyền đọc phải làm validation fail.
3. Webhook mới gửi canary vào đúng channel đã gắn.
4. Bot token mới xác thực đúng app/workspace.
5. Bot không có scope hoặc chưa ở channel phải được phát hiện trước cutover.
6. Route mới chỉ được publish sau khi toàn bộ validation thành công.
7. Worker đang xử lý snapshot cũ ghi đúng config version trong attempt.
8. Worker mới sử dụng version active mới.
9. Rollback pointer khôi phục version cũ nếu secret cũ còn hiệu lực.
10. Secret cũ bị revoke làm rollback validation fail rõ ràng.
11. OAuth refresh đồng thời cho cùng installation chỉ có một process thắng.
12. Token pair mới được lưu đầy đủ trước khi installation pointer đổi version.
13. Config reload lỗi không làm runtime mất config đang hoạt động.
14. Không có secret trong logs, metrics, traces hoặc exception.
15. Queue backlog và oldest age không vượt ngưỡng sau cutover.
16. Message canary không bị gửi lặp khi response timeout.

Dùng test workspace hoặc channel canary để kiểm tra thật. Unit test chỉ xác minh validator và config transition; nó không chứng minh Slack workspace đã cấp quyền đúng hoặc webhook thực sự gắn với channel mong muốn.

## 27. Runbook đổi channel và webhook

| Bước | Người thực hiện | Bằng chứng hoàn tất |
|---|---|---|
| Xác nhận yêu cầu và audience | Route owner + requester | Change record được duyệt |
| Kiểm tra channel mới | Workspace admin/owner | Channel ID, workspace và membership |
| Provision webhook mới | App/workspace admin | Secret version mới được tạo |
| Validate secret access | Platform/SRE | Service identity resolve được secret |
| Canary | Notification operator | Message test đúng channel |
| Activate config | Release owner | Active config version mới |
| Observe | On-call | Delivery metrics ổn định |
| Drain old version | Platform/SRE | Không còn attempt dùng secret cũ |
| Revoke old webhook | App/workspace admin | Credential cũ không còn dùng được |
| Close change | Change owner | Audit và rollback record hoàn chỉnh |

Nếu thay channel bằng Web API, bước provision webhook được thay bằng xác minh bot token, scope và channel membership. Giữ các checkpoint còn lại.

## 28. Runbook xoay token

| Bước | Việc cần làm | Điểm kiểm soát |
|---|---|---|
| 1 | Xác định installation và token type | Không nhầm xoxb/xapp/signing secret |
| 2 | Tạo hoặc refresh credential mới | Đúng app, workspace và scopes |
| 3 | Lưu secret version mới | Không ghi plaintext vào config |
| 4 | Validate credential | Auth check và canary |
| 5 | Activate config/installation pointer | Atomic version switch |
| 6 | Theo dõi worker | Không có invalid_auth/missing_scope tăng |
| 7 | Drain consumer cũ | Không còn request dùng token cũ |
| 8 | Revoke credential cũ | Chỉ sau khi rollback window hoàn tất |
| 9 | Audit | Lưu actor, version và thời điểm |

Với OAuth token rotation, thay bước 2 bằng refresh flow được khóa theo installation và lưu access/refresh token mới như một cặp.

## 29. Mẫu change record

Có thể dùng mẫu sau trong hệ thống change management:

~~~text
Change ID:
Environment:
Slack app / workspace:
Route key:
Change type: channel | webhook | bot-token | app-token | signing-secret
Current config version:
New config version:
Current destination ID:
New destination ID:
Current secret reference/version:
New secret reference/version:
Owner / approver:
Canary result:
Activation time:
Observation window:
Rollback version:
Rollback credential still valid: yes/no
Old credential revoked at:
Final result:
~~~

Mẫu này chỉ lưu reference/version và metadata. Không điền token, refresh token, signing secret hoặc webhook URL vào change record.

## 30. Những lỗi vận hành thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đổi channel name nhưng không đổi ID/mapping | Message vẫn vào channel cũ hoặc không gửi được | Dùng channel ID và validate destination |
| Dùng webhook cũ cho channel mới | Message đi sai channel | Provision webhook gắn với channel mới |
| Revoke credential cũ trước cutover | Rollback không thể gửi | Giữ credential cũ trong rollback window |
| Xoay token nhưng không giữ workspace mapping | Dùng nhầm installation | Version token theo app/workspace installation |
| Hai pod cùng refresh một refresh token | Token pair bị race hoặc refresh thất bại | Distributed lock/CAS theo installation |
| Chỉ cập nhật access token | Lần refresh sau không dùng được | Lưu access/refresh token pair nguyên tử |
| Reload config từng field | Worker đọc cấu hình nửa cũ nửa mới | Validate snapshot rồi atomic swap |
| Gửi canary nhiều lần sau timeout | Spam channel | Kiểm tra kết quả trước khi redrive |
| Dual-send toàn bộ traffic | Duplicate và rò rỉ audience | Canary có giới hạn, một route tại một thời điểm |
| Rollback config nhưng secret đã revoke | Route cũ không hoạt động | Validate credential trước rollback |
| Ghi webhook URL vào log | Credential bị lộ | Redact và dùng secret manager |
| Không theo dõi config version | Khó điều tra pod dùng cấu hình nào | Gắn version vào attempt/log |

## 31. Checklist đóng change

- [ ] Change có owner, approver, phạm vi và thời gian thực hiện.
- [ ] Channel ID/workspace/audience đã được xác minh.
- [ ] Bot membership và scopes phù hợp với transport.
- [ ] Webhook mới được provision cho đúng channel.
- [ ] Token mới thuộc đúng app installation.
- [ ] Secret value chỉ nằm trong secret manager.
- [ ] Config version mới đã được validate đầy đủ.
- [ ] Canary đã xuất hiện đúng channel và không chứa dữ liệu nhạy cảm.
- [ ] Config được activate bằng thao tác atomic.
- [ ] Worker attempt ghi lại config/credential version.
- [ ] Các chỉ số delivery, failure, 429, timeout và queue age ổn định.
- [ ] Job đang chạy bằng version cũ đã được drain hoặc xử lý theo policy.
- [ ] Rollback version và credential còn hiệu lực trong thời gian cần thiết.
- [ ] Credential cũ chỉ bị revoke sau khi rollout/rollback window hoàn tất.
- [ ] Không còn secret cũ trong log, ticket, config diff hoặc artifact.
- [ ] Change record có kết quả và bằng chứng hoàn tất.

Đổi channel, thay webhook và xoay token là các thay đổi có quan hệ với nhau nhưng có vòng đời riêng. Hãy quản lý routing bằng config version, credential bằng secret version, xác minh destination trước khi activate và giữ đường rollback còn khả dụng cho tới khi rollout ổn định. Khi có sự cố, chuyển lại config chỉ an toàn nếu credential và quyền của phiên bản trước vẫn còn hiệu lực.

## Tài liệu tham khảo

- [Slack: Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: OAuth token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack: OAuth v2 access](https://docs.slack.dev/reference/methods/oauth.v2.access/)
- [Slack: Installing with OAuth](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Java: AtomicReference](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
