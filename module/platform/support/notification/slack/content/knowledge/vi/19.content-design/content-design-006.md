# Định tuyến theo nhóm phụ trách và tránh gửi cùng nội dung đến quá nhiều nơi

Một thông báo Slack chỉ hữu ích khi tới đúng nhóm có trách nhiệm xử lý. Nếu cảnh báo của payment-api được gửi đồng thời vào #backend, #platform, #on-call, #incidents và channel của dự án, người đọc khó biết nơi nào là nguồn chính, ai phải phản hồi và nên trao đổi ở đâu. Việc phát cùng nội dung đến nhiều nơi còn làm tăng số message, mention, retry và nguy cơ rate limit.

Hệ thống thông báo cho Java/Spring nên có một lớp định tuyến độc lập với logic nghiệp vụ và transport. Lớp này xác định workspace, channel chính, nhóm phụ trách và cách xử lý cập nhật dựa trên thuộc tính của sự kiện. Sau đó, chính sách phân phối quyết định có cần broadcast thêm hay chỉ gửi một message và tiếp tục trao đổi trong thread.

Bài học này trình bày cách xây dựng routing theo service/team ownership, quản lý channel đích bằng Slack channel ID, chọn một nơi nhận chính, kiểm soát fan-out, xử lý fallback, gộp nội dung trùng và kiểm thử quyết định định tuyến. Mục tiêu là thông báo đến đúng người chịu trách nhiệm mà không làm nhiều channel nhận cùng một cảnh báo không cần thiết.

## 1. Phân biệt định tuyến, phân phối và người nhận

Ba quyết định thường bị gộp vào một đoạn code gửi message:

- **Định tuyến (routing)**: xác định workspace và channel nào nhận message.
- **Phân phối (fan-out)**: quyết định một sự kiện được gửi tới bao nhiêu destination.
- **Người nhận (audience)**: xác định nhóm hoặc cá nhân cần được thông báo, có thể qua mention hoặc membership của channel.

Ví dụ một incident của payment-api:

| Quyết định | Kết quả |
|---|---|
| Routing | Workspace production-vn, channel #team-payment |
| Primary destination | Channel ID C012PAYMENT |
| Audience | Payment on-call |
| Fan-out | Không gửi bản sao tới #team-backend |
| Updates | Reply trong thread của incident |
| Escalation | Chỉ gửi tới #incident-command khi severity tăng lên CRITICAL |

Nếu gửi message vào năm channel, đó là fan-out. Nếu chỉ gửi vào một channel nhưng mention sai nhóm, routing đúng mà audience sai. Nếu gửi vào channel đúng nhưng mỗi lần cập nhật lại tạo message mới, destination đúng nhưng chính sách phân phối gây nhiễu.

Nên tách các bước này thành những policy riêng để có thể kiểm tra và thay đổi độc lập.

## 2. Xác định nhóm phụ trách từ dữ liệu nghiệp vụ

Không nên suy ra team chỉ từ tên channel hoặc chuỗi service một cách tùy tiện. Ứng dụng cần một nguồn dữ liệu có thẩm quyền về ownership.

Nguồn ownership có thể là:

- Service catalog lưu service owner và support team.
- Cấu hình routing được quản lý trong repository.
- Bảng mapping service-to-team trong database.
- Metadata của deployment hoặc incident management system.
- Quy tắc theo domain nghiệp vụ đã được phê duyệt.

Một sự kiện nên mang theo các thuộc tính đủ để định tuyến:

| Thuộc tính | Ví dụ | Vai trò |
|---|---|---|
| workspace_key | production-vn | Chọn Slack installation |
| service | payment-api | Tìm team sở hữu |
| owner_team | payments | Xác định nhóm phụ trách |
| environment | production | Chọn route theo môi trường |
| event_type | incident.opened | Chọn chính sách phân phối |
| severity | HIGH | Quyết định escalation |
| incident_id | INC-2026-031 | Dedupe và nhóm cập nhật |
| correlation_id | evt-01J... | Truy vết từ nguồn tới delivery |

owner_team có thể được tính từ service catalog thay vì tin trực tiếp giá trị do caller gửi. Nếu event đầu vào có cả service và owner_team nhưng hai trường không khớp catalog, routing nên từ chối hoặc đưa vào luồng kiểm tra, không âm thầm gửi theo team do caller tự khai báo.

### 2.1. Ownership phải có người chịu trách nhiệm rõ ràng

Một team có thể sở hữu nhiều service; một service cũng có thể có primary owner và secondary/supporting team. Hãy xác định ai là primary owner để tránh một cảnh báo có nhiều nhóm cùng nghĩ nhóm khác sẽ xử lý.

Ví dụ:

| Service | Primary owner | Supporting team |
|---|---|---|
| payment-api | Payments | Platform |
| catalog-api | Commerce | Search |
| identity-api | Identity | Security |
| notification-worker | Platform | Product team |

Supporting team không tự động trở thành destination cho mọi cảnh báo. Chỉ thêm nhóm hỗ trợ khi event cần chuyên môn hoặc hành động của nhóm đó.

Nếu service chưa có owner, dùng một fallback route được quản lý rõ ràng, ví dụ #service-ownership-triage. Ghi nhận owner_missing để service catalog được bổ sung. Không broadcast cảnh báo tới tất cả team chỉ vì không tìm được owner.

## 3. Dùng Slack channel ID làm định danh destination

Trong code, nên lưu Slack channel ID thay vì phụ thuộc vào channel name như #team-payment.

Tên channel có thể đổi, channel có thể bị archive, và cùng một tên có thể tồn tại trong nhiều workspace. Channel ID ổn định hơn trong phạm vi workspace.

Ví dụ cấu hình:

~~~yaml
slack:
  routes:
    production-vn:
      payments:
        primaryChannelId: "C012PAYMENT"
        mentionUserGroupId: "S012PAYONCALL"
      platform:
        primaryChannelId: "C012PLATFORM"
      ownership-triage:
        primaryChannelId: "C012TRIAGE"
~~~

Các ID trên chỉ là dữ liệu minh họa. Trong production, chúng phải được lấy từ Slack installation và channel đã xác minh.

Một destination nên được xác định bằng cặp:

~~~text
workspace_id + channel_id
~~~

Không dùng riêng channel ID làm khóa toàn cục vì routing nhiều workspace phải giữ đúng phạm vi installation.

Nếu cần hiển thị channel name trong giao diện quản trị, có thể lưu thêm tên để tiện đọc, nhưng lúc gửi vẫn dùng ID. Khi channel bị archive hoặc bot bị remove khỏi channel, sender cần trả lỗi routing rõ ràng và đưa route vào trạng thái cần sửa.

## 4. Thiết kế routing matrix

Routing matrix mô tả team nào nhận loại event nào, trong môi trường nào và bằng cách nào.

Ví dụ:

| Environment | Owner team | Event type | Primary channel | Fan-out |
|---|---|---|---|---|
| Production | Payments | Incident opened | #team-payment | Không |
| Production | Payments | Severity critical | #team-payment | Escalate #incident-command |
| Production | Platform | Deployment failed | #team-platform | Không |
| Staging | Payments | Deployment completed | #team-payment-staging | Không |
| Production | Commerce | Job failed | #team-commerce | Không |
| Any | Unknown | Incident opened | #service-ownership-triage | Không |

Routing matrix cần xác định cả trường hợp không khớp rule. Không nên có fallback ngầm tới channel mặc định chung nếu channel đó có nhiều người không cần nhận cảnh báo.

Thứ tự áp dụng rule nên rõ ràng:

1. Xác thực workspace/installation.
2. Xác định service và primary owner.
3. Xác định event type và severity.
4. Áp dụng rule cụ thể nhất.
5. Chọn primary destination.
6. Tính toán escalation/fan-out nếu policy cho phép.
7. Kiểm tra destination đang hoạt động và bot có quyền gửi.
8. Ghi lại quyết định routing.

Rule cụ thể hơn nên thắng rule tổng quát. Ví dụ rule production + payments + incident.critical có thể ghi đè rule chung production + payments + incident.*.

Nếu hai rule cùng độ ưu tiên nhưng trỏ tới hai primary channel khác nhau, cấu hình cần bị từ chối khi validate. Không chọn ngẫu nhiên rule đầu tiên trong danh sách.

## 5. Mô hình cấu hình routing có version

Routing policy thay đổi theo ownership, team và cấu trúc channel. Nên quản lý cấu hình có version và có thể audit.

Ví dụ YAML:

~~~yaml
version: 12
workspaceKey: production-vn
defaultRoute: ownership-triage

teams:
  payments:
    primary:
      channelId: C012PAYMENT
    mention:
      userGroupId: S012PAYONCALL
      onlyFor:
        - incident.critical

  platform:
    primary:
      channelId: C012PLATFORM

  commerce:
    primary:
      channelId: C012COMMERCE

rules:
  - id: payment-critical-escalation
    service: payment-api
    environment: production
    eventType: incident.critical
    ownerTeam: payments
    escalation:
      channelId: C012INCIDENT
      mode: additional

  - id: payment-normal-incident
    service: payment-api
    environment: production
    eventType: incident.*
    ownerTeam: payments
    escalation: none
~~~

Cấu hình minh họa cho thấy primary channel luôn được xác định theo owner team; escalation là một hành động riêng có điều kiện. Hãy validate channel ID, workspace key, team key, rule priority và destination trước khi publish cấu hình.

Không đưa bot token hoặc webhook URL vào file routing. Cấu hình chỉ chứa destination ID và reference tới installation/secret store.

### 5.1. Thay đổi routing an toàn

Khi cập nhật routing:

- Validate cấu hình mới trước khi kích hoạt.
- Kiểm tra destination tồn tại trong workspace.
- Kiểm tra bot có thể post message vào channel.
- Kiểm tra không có hai rule primary cùng ưu tiên và cùng điều kiện.
- Lưu version, người thay đổi và thời điểm thay đổi.
- Cho phép rollback về version trước.
- Không thay đổi destination của job đã gửi.
- Với job đang chờ, xác định rõ dùng routing version lúc tạo hay routing version hiện tại.

Một lựa chọn tốt là lưu routing_version vào notification job. Khi worker xử lý, nó dùng đúng policy version đã được quyết định lúc tạo job, trừ khi loại event cho phép re-route. Điều này giúp audit vì sao cảnh báo đã được gửi tới channel cụ thể.

## 6. Chọn một primary destination cho mỗi sự kiện

Mặc định, một sự kiện chỉ nên có một channel chính. Người nhận biết đây là nơi trao đổi và theo dõi trạng thái của sự kiện.

Ví dụ incident của payment-api:

~~~text
Incident INC-2026-031
  |
  +--> Primary: #team-payment
          |
          +--> Root message
          +--> Investigation updates in thread
          +--> Recovery update in same thread
~~~

Không gửi cùng root message tới #team-payment, #team-platform và #incidents chỉ để mọi người đều nhìn thấy. Nếu Platform cần hỗ trợ, mention đúng nhóm hoặc tạo escalation có chủ đích. Channel incident command chỉ nhận bản cập nhật khi mức độ hoặc vai trò điều phối yêu cầu.

Một primary destination giúp:

- Xác định nơi chịu trách nhiệm chính.
- Tránh thảo luận phân tán giữa nhiều channel.
- Giảm số message trùng.
- Dễ lưu channel_id và message_ts để cập nhật thread.
- Dễ đo delivery success và queue age theo route.

Có thể gửi bản tin tổng hợp định kỳ tới một channel quản lý, nhưng đó là một notification type khác, có nội dung tổng hợp và cadence riêng; không phải bản sao tự động của mọi cảnh báo.

## 7. Khi nào được phép fan-out?

Fan-out có ích khi nhiều nhóm thực sự phải hành động độc lập hoặc một sự kiện có phạm vi ảnh hưởng liên team. Nhưng fan-out phải dựa trên policy, không dựa trên việc “có thể channel này cũng quan tâm”.

Các trường hợp có thể fan-out:

- Incident critical cần team owner và incident command cùng điều phối.
- Sự cố bảo mật cần security team và service owner xử lý song song.
- Sự kiện ảnh hưởng nhiều service có owner khác nhau.
- Một deployment platform ảnh hưởng tới nhiều nhóm downstream và mỗi nhóm cần hành động cụ thể.

Các trường hợp không nên fan-out:

- Một service lỗi nhưng nhiều team chỉ cần biết để tham khảo.
- Mỗi lần retry đều gửi lại vào tất cả channel.
- Một incident cập nhật trạng thái nhỏ nhưng lại phát root message mới.
- Chỉ vì không tìm được owner.
- Cùng một thông báo được gửi vào channel team, channel dự án và channel tổng hợp mà không có nội dung khác biệt.

Trước khi thêm destination, hãy trả lời: nhóm nhận ở destination đó cần làm hành động gì? Nếu không có hành động độc lập, không cần gửi bản sao.

### 7.1. Fan-out có giới hạn và có lý do

Mỗi route có thể định nghĩa:

- maxDestinations: số destination tối đa cho một notification.
- allowedEventTypes: loại event được phép fan-out.
- minimumSeverity: severity tối thiểu để thêm destination.
- destinationRole: primary, escalation hoặc awareness.
- reason: lý do business để thêm destination.

Ví dụ policy:

~~~yaml
fanout:
  maxDestinations: 2
  rules:
    - eventType: incident.critical
      destinations:
        - channelId: C012PAYMENT
          role: primary
        - channelId: C012INCIDENT
          role: escalation
    - eventType: incident.opened
      destinations:
        - channelId: C012PAYMENT
          role: primary
~~~

Giới hạn 2 chỉ là ví dụ. Con số phù hợp tùy mô hình tổ chức. Điều quan trọng là mọi destination bổ sung phải xuất phát từ rule rõ ràng và có lý do audit được.

Không cho caller truyền danh sách channel tùy ý vào API gửi thông báo. Caller chỉ nên gửi event và thuộc tính nghiệp vụ; routing service mới có quyền quyết định destination.

## 8. Escalation khác với broadcast

Escalation là thay đổi có chủ đích về mức độ phản ứng hoặc nhóm chịu trách nhiệm. Broadcast chỉ sao chép thông tin đến nhiều nơi.

Ví dụ:

- Incident ban đầu ở #team-payment.
- Sau 10 phút chưa có owner acknowledge, policy escalation gửi tới #incident-command.
- Severity tăng lên CRITICAL, incident commander được mention.
- Sau khi có người nhận trách nhiệm, các cập nhật tiếp theo tiếp tục trong thread chính.

Escalation nên có trigger cụ thể:

- Severity tăng.
- Không có acknowledgement trong thời hạn.
- Impact vượt ngưỡng.
- Incident lan sang service khác.
- Owner team yêu cầu hỗ trợ.

Không gửi lại cùng một cảnh báo ở mọi lần polling để nhắc người nhận. Nếu cần nhắc, dùng một reminder có cadence, trạng thái acknowledgement và giới hạn số lần gửi.

Mỗi escalation nên có escalation_level hoặc escalation_id để tránh lặp cùng cấp. Khi đã escalated, không tạo lại cùng escalation chỉ vì worker xử lý event trùng.

## 9. Dùng thread để giữ cập nhật cùng một sự kiện

Sau khi gửi root message tới primary channel, lưu channel_id, message_ts và incident_id. Các cập nhật cùng incident được gửi vào thread bằng thread_ts của root message.

Ví dụ:

~~~text
#team-payment

[HIGH] INC-2026-031 — Payment API lỗi database
Impact: Yêu cầu thanh toán mới có thể thất bại.
Owner: Payments on-call
Next: Kiểm tra connection pool.
Mở incident: ...

  ├── 10:48 — Đã xác nhận lỗi tại db-prod-02.
  ├── 11:02 — Đã chuyển traffic sang node dự phòng.
  └── 11:15 — Service đã phục hồi, tiếp tục theo dõi.
~~~

Thread giúp tránh một incident tạo hàng loạt root message mới. Cũng không cần gửi cùng một reply vào tất cả channel từng nhận escalation. Channel escalation có thể nhận một bản cập nhật kết quả khi vai trò điều phối yêu cầu; phần điều tra chi tiết vẫn nằm trong thread chính.

Lưu message reference theo destination:

~~~sql
CREATE TABLE slack_notification_destination (
    id BIGSERIAL PRIMARY KEY,
    notification_id VARCHAR(64) NOT NULL,
    workspace_id VARCHAR(32) NOT NULL,
    channel_id VARCHAR(32) NOT NULL,
    destination_role VARCHAR(24) NOT NULL,
    message_ts VARCHAR(32),
    thread_ts VARCHAR(32),
    delivery_status VARCHAR(24) NOT NULL,
    routing_version BIGINT NOT NULL,
    UNIQUE (notification_id, workspace_id, channel_id)
);
~~~

Một notification có thể có nhiều destination khi fan-out được cho phép, nhưng mỗi destination có delivery record riêng. Không dùng một message_ts chung cho mọi channel.

## 10. Chống gửi cùng nội dung nhiều lần

Có hai loại trùng cần phân biệt:

1. **Delivery duplicate**: cùng một job/event bị xử lý lại do retry, worker restart hoặc broker redelivery.
2. **Semantic duplicate**: hai event khác ID nhưng mô tả cùng một trạng thái hoặc cùng một incident.

Dùng idempotency key để ngăn delivery duplicate. Với semantic duplicate, cần một business key và policy aggregation.

Ví dụ khóa nghiệp vụ:

~~~text
workspace_id : incident_id : notification_type : state_version
~~~

Ví dụ:

~~~text
T012ABCDEF:INC-2026-031:INCIDENT_OPENED:1
T012ABCDEF:INC-2026-031:INCIDENT_UPDATE:4
T012ABCDEF:INC-2026-031:INCIDENT_RESOLVED:5
~~~

Nếu cùng INCIDENT_OPENED ở version 1 đã được gửi, một event khác tạo lại cùng nội dung sẽ được deduplicate. Khi state version đổi, cập nhật có ý nghĩa mới vẫn có thể được gửi.

Không dedupe chỉ theo service + severity. Hai incident độc lập của cùng service có thể xảy ra đồng thời. Business key phải chứa định danh sự kiện/incident hoặc aggregate phù hợp.

### 10.1. Lưu dedupe key có unique constraint

Ví dụ bảng delivery idempotency:

~~~sql
CREATE TABLE slack_delivery_dedupe (
    idempotency_key VARCHAR(256) PRIMARY KEY,
    notification_id VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ
);
~~~

Khi tạo delivery, insert key nguyên tử. Nếu key đã tồn tại, không tạo thêm delivery cho cùng destination và cùng semantic event.

Nếu fan-out được phép, cần xác định khóa theo destination hoặc lưu một notification-level key rồi tạo các destination record có unique constraint riêng. Đừng vô tình dùng một key chung khiến destination escalation hợp lệ bị chặn.

### 10.2. Dedupe theo nội dung có giới hạn

Hash nội dung có thể giúp nhận diện message giống hệt, nhưng không nên là khóa duy nhất. Nội dung giống nhau có thể thuộc hai incident khác nhau; nội dung thay đổi dấu câu có thể vẫn là cùng sự kiện.

Nếu dùng content hash, kết hợp với business identity, event type, destination và một time window. Ví dụ:

~~~text
hash(
  workspace_id,
  incident_id,
  event_type,
  destination_id,
  normalized_payload
)
~~~

Không đưa token, webhook URL hoặc dữ liệu cá nhân vào hash input có thể log. Có thể dùng HMAC nếu payload có dữ liệu nhạy cảm và cần một fingerprint không thể suy ngược trực tiếp.

## 11. Gộp các cập nhật thành một thông báo

Khi cùng service phát ra nhiều event gần nhau, thay vì gửi từng event, có thể gom chúng thành một summary hoặc chỉ gửi khi state transition có ý nghĩa.

Ví dụ 50 lần timeout trong hai phút:

~~~text
Không nên:
  50 message giống nhau trong #team-payment

Nên:
  Một cảnh báo:
  payment-api ghi nhận 50 timeout trong 2 phút.
  Impact: checkout có thể thất bại.
  Trạng thái: Đang điều tra.
  Mở incident: INC-2026-031
~~~

Các kỹ thuật:

- **Coalescing**: gom nhiều event cùng loại trong một cửa sổ ngắn.
- **Aggregation**: gửi count, khoảng thời gian và mẫu lỗi đại diện.
- **Debounce**: chờ một khoảng ngắn trước khi gửi để tránh alert nhấp nháy.
- **State transition**: chỉ gửi khi trạng thái chuyển từ OK sang DEGRADED, OPEN sang RESOLVED hoặc severity thay đổi.
- **Thread update**: cập nhật cùng incident vào thread thay vì tạo root message mới.
- **Digest**: gom thông tin không khẩn cấp thành bản tin theo lịch.

Không trì hoãn critical alert chỉ để chờ aggregation window. Policy cần có ngoại lệ theo severity và loại sự kiện.

## 12. Routing fallback và lỗi destination

Một route có thể không gửi được vì:

- Channel ID không tồn tại hoặc channel đã archive.
- Bot chưa được mời vào channel.
- Installation bị uninstall hoặc credential hết hiệu lực.
- Workspace không khớp với route.
- Channel đã bị thay thế nhưng cấu hình chưa cập nhật.
- Slack API trả lỗi quyền hoặc destination.

Không fallback sang channel của workspace khác. Không gửi vào channel mặc định rộng hơn nếu chưa có policy rõ ràng.

Có thể phân loại:

| Lỗi | Xử lý |
|---|---|
| Unknown service owner | Route tới ownership triage đã cấu hình |
| Unknown workspace installation | BLOCKED, cần cấu hình installation |
| Channel archived/not found | BLOCKED, cần cập nhật route |
| Bot not in channel | BLOCKED, mời bot hoặc chọn destination hợp lệ |
| HTTP 429 | Retry theo Retry-After, giữ nguyên destination |
| HTTP 5xx/network | Retry theo backoff, giữ idempotency |
| Missing permission | Không retry vô hạn; cảnh báo cấu hình |
| Destination disabled | Không tự chọn channel thay thế |

Nếu fallback được phép, nó phải cùng workspace và được cấu hình riêng cho từng loại thông báo. Ghi fallback_reason và destination thực tế để audit.

Với incident critical, nếu primary destination lỗi, có thể dùng một emergency route đã phê duyệt. Không broadcast tùy tiện tới mọi channel chỉ để tăng khả năng có người nhìn thấy.

## 13. Thiết kế routing service trong Java/Spring

Tách model sự kiện, resolver và policy phân phối.

Ví dụ model:

~~~java
public record SlackRoutingEvent(
    String workspaceKey,
    String service,
    String environment,
    String eventType,
    String severity,
    String incidentId,
    long stateVersion
) {}
~~~

Kết quả routing:

~~~java
public record SlackDestination(
    String workspaceId,
    String channelId,
    DestinationRole role,
    String mentionUserGroupId
) {}

public enum DestinationRole {
    PRIMARY,
    ESCALATION,
    AWARENESS
}

public record SlackRoutingDecision(
    List<SlackDestination> destinations,
    long routingVersion,
    String reason
) {}
~~~

Resolver:

~~~java
public interface SlackRoutingResolver {
    SlackRoutingDecision resolve(SlackRoutingEvent event);
}
~~~

Phân phối:

~~~java
public class SlackNotificationDispatcher {
    private final SlackRoutingResolver routingResolver;
    private final SlackDeliveryService deliveryService;

    public void dispatch(SlackRoutingEvent event, SlackMessage message) {
        SlackRoutingDecision decision = routingResolver.resolve(event);

        if (decision.destinations().isEmpty()) {
            throw new NoSlackRouteException(event.service());
        }

        for (SlackDestination destination : decision.destinations()) {
            deliveryService.deliver(
                destination,
                message,
                event.incidentId(),
                decision.routingVersion()
            );
        }
    }
}
~~~

Đây là ví dụ tối giản. SlackRoutingResolver phải validate workspace và channel, áp dụng giới hạn fan-out, dedupe theo destination và trả về decision có thể audit. SlackDeliveryService chịu trách nhiệm gửi từng delivery record, rate limit và retry. Không để business service tự lặp qua danh sách channel.

Trong production, có thể tách bước resolve và persist decision thành transaction tạo notification job; worker sau đó gửi các destination đã được quyết định. Điều này giúp tránh routing policy thay đổi giữa lúc event phát sinh và lúc retry.

## 14. Chọn thời điểm snapshot routing

Có hai chiến lược:

| Chiến lược | Ý nghĩa | Phù hợp |
|---|---|---|
| Snapshot at creation | Lưu destination và routing version lúc tạo notification | Incident, audit, thông báo cần nhất quán |
| Resolve at delivery | Tính destination khi worker sắp gửi | Digest hoặc thông báo có thể đi theo ownership mới nhất |

Với incident đang mở, thường nên snapshot primary channel lúc tạo để các cập nhật tiếp tục trong cùng thread. Nếu team owner đổi trong lúc incident đang mở, có thể có một quy trình handoff rõ ràng: thông báo cho owner mới, lưu channel mới và cập nhật routing state.

Với reminder chưa gửi hoặc digest định kỳ, có thể resolve lại theo cấu hình mới trước khi gửi. Tuy nhiên, phải kiểm tra destination vẫn thuộc đúng workspace và lưu version thực tế đã dùng.

Không trộn hai chiến lược mà không ghi lại quyết định. Nếu retry tự resolve sang channel mới sau mỗi lần thất bại, cùng một notification có thể xuất hiện ở nhiều nơi.

## 15. Mention nhóm phụ trách đúng lúc

Mention có thể giúp thông báo được chú ý, nhưng mention sai hoặc quá nhiều sẽ làm người nhận bỏ qua cảnh báo.

Slack hỗ trợ mention user group bằng ID user group theo cú pháp:

~~~text
<!subteam^S012PAYONCALL>
~~~

Dùng ID đã được xác minh trong workspace; không tự ghép tên như @payments-oncall rồi giả định Slack sẽ resolve đúng nhóm.

Policy mention nên xét:

- Severity.
- Event type.
- Primary owner.
- Acknowledgement state.
- Quiet hours và quy trình on-call.
- Người nhận đã được mention trong incident hiện tại chưa.

Ví dụ:

| Event | Mention |
|---|---|
| Deployment thành công | Không mention |
| Incident MEDIUM | Không mention hoặc mention owner theo policy |
| Incident HIGH | Mention on-call của primary team |
| Incident CRITICAL | Mention on-call và escalation role |
| Thread update không đổi severity | Không lặp mention |
| Incident resolved | Không mention lại toàn nhóm trừ khi quy trình yêu cầu |

Không dùng @channel, @here hoặc @everyone làm mặc định. Nếu cần mention rộng, phải có rule rõ ràng và giới hạn theo severity.

Lưu mentioned_group_ids hoặc mention_state để tránh gửi cùng mention trong mỗi lần cập nhật. Một lần escalation mới có thể được phép mention lại nếu policy xác định đó là state transition mới.

## 16. Quản lý channel lifecycle và quyền bot

Routing policy có thể đúng về mặt dữ liệu nhưng gửi thất bại nếu bot không có quyền truy cập channel.

Khi thêm route mới:

1. Xác minh channel ID thuộc workspace dự kiến.
2. Kiểm tra channel chưa archive.
3. Mời bot vào private/public channel theo quy trình quản trị.
4. Xác minh bot có thể post message.
5. Gửi test notification không chứa dữ liệu production.
6. Đánh dấu route ACTIVE sau khi xác minh.

Định kỳ kiểm tra các route quan trọng và cảnh báo nếu channel bị archive hoặc bot bị remove. Không kiểm tra channel bằng cách gửi message thử thường xuyên vào channel thật; dùng API đọc thông tin hoặc một channel kiểm thử riêng.

Nếu channel bị đổi tên, ID vẫn là khóa định tuyến. Cập nhật display name trong cấu hình quản trị nhưng không cần thay destination nếu channel ID vẫn hợp lệ.

## 17. Điều phối rate limit theo destination

Khi fan-out nhiều destination, mỗi channel có giới hạn gửi riêng và workspace cũng có giới hạn tổng thể. Routing service cần phối hợp với sender limiter.

Ví dụ một incident critical gửi tới hai channel:

~~~text
Notification job
      |
      +--> Workspace limiter
      |
      +--> Primary channel limiter
      |
      +--> Escalation channel limiter
~~~

Không gửi đồng thời hàng chục bản sao rồi chờ Slack trả 429. Hãy áp dụng fan-out cap trước khi tạo delivery jobs, sau đó mỗi destination đi qua rate limiter phù hợp.

Nếu một destination bị 429, chỉ trì hoãn delivery của destination đó. Không nhất thiết trì hoãn primary channel khác nếu quota và policy của chúng độc lập. Nhưng vẫn phải tuân thủ giới hạn workspace/method tương ứng.

Retry không được tạo một delivery mới với idempotency key khác. Giữ nguyên notification_id, destination key và attempt history để không phát sinh bản sao khi worker restart.

## 18. Audit quyết định định tuyến

Khi người vận hành hỏi “Vì sao cảnh báo này gửi vào channel đó?”, hệ thống cần trả lời được.

Lưu một routing decision record gồm:

- Notification ID và event ID.
- Workspace/installation key.
- Service và owner team đã resolve.
- Event type, severity và environment.
- Routing version.
- Primary destination.
- Các destination bổ sung và role.
- Lý do fan-out/escalation.
- Fallback reason nếu có.
- Dedupe decision.
- Thời điểm quyết định.

Ví dụ:

~~~json
{
  "notification_id": "ntf-01JXYZ123",
  "workspace_key": "production-vn",
  "service": "payment-api",
  "owner_team": "payments",
  "event_type": "incident.critical",
  "routing_version": 12,
  "destinations": [
    {
      "channel_id": "C012PAYMENT",
      "role": "PRIMARY",
      "reason": "service_owner"
    },
    {
      "channel_id": "C012INCIDENT",
      "role": "ESCALATION",
      "reason": "critical_severity"
    }
  ]
}
~~~

Không ghi token, webhook URL hoặc payload nhạy cảm vào routing audit. Có thể lưu hash/reference tới payload để truy vết mà không sao chép toàn bộ dữ liệu.

## 19. Metrics để đo fan-out và nhiễu

Theo dõi không chỉ số message gửi thành công mà cả số destination trên mỗi notification.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| slack_routing_decisions_total | Tổng số quyết định routing |
| slack_routing_no_owner_total | Số event không tìm được owner |
| slack_routing_fallback_total | Số lần dùng fallback |
| slack_notification_destinations_per_event | Số destination trên một event |
| slack_notification_fanout_total | Tổng số delivery bổ sung ngoài primary |
| slack_delivery_duplicate_suppressed_total | Số delivery bị chặn do dedupe |
| slack_delivery_by_destination_total | Số delivery theo loại destination |
| slack_route_blocked_total | Số route bị block do quyền hoặc cấu hình |
| slack_thread_updates_total | Số cập nhật được gửi trong thread |
| slack_escalations_total | Số lần escalation |

Các chỉ số chất lượng:

- Tỷ lệ notification có đúng một primary destination.
- Fan-out trung bình và p95.
- Tỷ lệ duplicate bị suppress.
- Số cảnh báo tới ownership triage.
- Số route lỗi do bot không có quyền.
- Số lần mention nhóm on-call.
- Tỷ lệ incident được cập nhật trong thread thay vì tạo root message mới.

Không dùng channel ID làm metric label nếu số destination lớn và thay đổi thường xuyên; dùng log hoặc bảng audit để tra cứu chi tiết.

## 20. Kiểm thử routing và fan-out

Cần test resolver riêng với routing matrix và test dispatcher để bảo đảm số delivery đúng policy.

| Tình huống | Input | Kết quả mong đợi |
|---|---|---|
| Service có owner | payment-api, production | Primary #team-payment |
| Severity tăng CRITICAL | Incident payment | Primary + escalation channel theo rule |
| Severity HIGH | Incident payment | Chỉ primary, nếu policy không escalation |
| Service chưa có owner | Unknown service | Ownership triage, ghi owner_missing |
| Workspace không tồn tại | Workspace key sai | Blocked, không fallback sang workspace khác |
| Rule xung đột | Hai primary cùng độ ưu tiên | Config validation thất bại |
| Channel archived | Destination không hoạt động | Route blocked, cần sửa cấu hình |
| Bot chưa ở channel | Permission thiếu | Blocked, không gửi vòng lặp sang channel khác |
| Event duplicate | Cùng business key | Không tạo delivery trùng |
| Incident update | Cùng incident đã có root message | Reply trong thread chính |
| Incident resolved | State version mới | Một recovery update, không phát nhiều root message |
| Fan-out vượt cap | Nhiều rule matching | Từ chối cấu hình hoặc giới hạn theo policy |
| Retry một destination | HTTP 429 | Retry cùng destination/idempotency key |
| Routing config đổi | Job lưu version cũ | Dùng snapshot hoặc policy re-route đã quy định |
| Mention đã gửi | Update không đổi severity | Không mention lặp |

Ví dụ unit test cho resolver:

~~~java
@Test
void routesPaymentIncidentToItsPrimaryOwner() {
    SlackRoutingEvent event = new SlackRoutingEvent(
        "production-vn",
        "payment-api",
        "production",
        "incident.opened",
        "HIGH",
        "INC-2026-031",
        1L
    );

    SlackRoutingDecision decision = resolver.resolve(event);

    assertThat(decision.destinations()).hasSize(1);
    assertThat(decision.destinations().get(0).channelId())
        .isEqualTo("C012PAYMENT");
    assertThat(decision.destinations().get(0).role())
        .isEqualTo(DestinationRole.PRIMARY);
}
~~~

Ví dụ test escalation:

~~~java
@Test
void criticalPaymentIncidentAddsOnlyConfiguredEscalation() {
    SlackRoutingEvent event = new SlackRoutingEvent(
        "production-vn",
        "payment-api",
        "production",
        "incident.critical",
        "CRITICAL",
        "INC-2026-031",
        2L
    );

    SlackRoutingDecision decision = resolver.resolve(event);

    assertThat(decision.destinations())
        .extracting(SlackDestination::channelId)
        .containsExactly("C012PAYMENT", "C012INCIDENT");
}
~~~

Tên model và test framework là ví dụ. Bổ sung test cho workspace thực tế, channel ID đã xác minh, rule precedence, fan-out cap, duplicate delivery và thread lifecycle.

## 21. Các lỗi thiết kế thường gặp

| Cách làm | Hệ quả | Cách sửa |
|---|---|---|
| Gửi mọi cảnh báo vào channel chung | Người phụ trách khó nhận biết trách nhiệm | Routing theo service owner |
| Suy owner từ tên channel | Đổi tên hoặc trùng tên làm sai route | Dùng service catalog và channel ID |
| Gửi mọi event tới nhiều team | Fan-out gây nhiễu và rate limit | Một primary destination, escalation có điều kiện |
| Không lưu routing version | Không giải thích được quyết định cũ | Snapshot version và audit record |
| Caller tự truyền danh sách channel | Có thể gửi nhầm hoặc quá nhiều nơi | Routing service kiểm soát destination |
| Dùng cùng message_ts cho nhiều channel | Thread reply sai destination | Lưu message reference riêng từng channel |
| Mỗi update tạo root message mới | Channel bị tràn thông báo | Dùng thread của incident |
| Mention @channel mặc định | Nhiều người bị làm phiền | Mention owner/on-call theo severity |
| Retry tạo notification ID mới | Một cảnh báo xuất hiện nhiều lần | Giữ idempotency key qua retry |
| Fallback sang channel bất kỳ | Dữ liệu có thể tới sai audience | Fallback được cấu hình trong cùng workspace |
| Dedupe chỉ theo service/severity | Gộp nhầm hai incident độc lập | Dùng incident/business identity |
| Không kiểm tra bot membership | Route đúng nhưng send thất bại | Validate quyền destination |

## 22. Checklist trước khi phát hành routing policy

- [ ] Mỗi service có primary owner hoặc fallback owner rõ ràng.
- [ ] Owner được lấy từ nguồn dữ liệu có thẩm quyền.
- [ ] Workspace được resolve trước khi chọn channel.
- [ ] Destination dùng channel ID, không phụ thuộc channel name.
- [ ] Mỗi notification có một primary destination.
- [ ] Fan-out chỉ được bật theo event type/severity cụ thể.
- [ ] Có giới hạn số destination và lý do escalation.
- [ ] Caller không thể tự truyền channel tùy ý.
- [ ] Routing rule có priority và không xung đột.
- [ ] Routing version được lưu cùng notification job.
- [ ] Có chính sách snapshot hoặc re-route rõ ràng.
- [ ] Incident update dùng thread root đúng channel.
- [ ] Mỗi destination có delivery record và message timestamp riêng.
- [ ] Dedupe phân biệt delivery duplicate và semantic duplicate.
- [ ] Mention chỉ gửi tới đúng owner/on-call khi cần.
- [ ] Bot có quyền post tại các destination đã cấu hình.
- [ ] Fallback không vượt workspace hoặc audience đã phê duyệt.
- [ ] Retry giữ nguyên idempotency key và destination.
- [ ] Có metric fan-out, duplicate suppression, fallback và route failure.
- [ ] Có test rule precedence, no-owner, escalation, retry và thread.

## 23. Nguyên tắc áp dụng

Định tuyến bắt đầu từ ownership của service và ngữ cảnh sự kiện. Hãy xác định workspace, owner team, event type và severity, sau đó chọn một primary channel bằng channel ID đã xác minh. Dùng thread để giữ các cập nhật của cùng incident ở một nơi.

Chỉ fan-out khi destination bổ sung có vai trò hành động độc lập và policy cho phép. Escalation phải có trigger, giới hạn và audit reason; không broadcast cùng nội dung chỉ để tăng số người nhìn thấy. Kết hợp idempotency, semantic dedupe, aggregation và rate limiting để tránh gửi lặp.

Lưu routing version và quyết định thực tế để giải thích vì sao message được gửi tới nơi đó. Khi không có owner hoặc destination lỗi, dùng fallback đã cấu hình và ghi nhận để sửa ownership/quyền truy cập. Thiết kế này giúp cảnh báo đến đúng nhóm, giữ một nguồn trao đổi chính và giảm nhiễu giữa các channel.

## 24. Tài liệu tham khảo chính thức

- [Slack Conversations API](https://docs.slack.dev/apis/web-api/using-the-conversations-api/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack message threading](https://docs.slack.dev/messaging/retrieving-messages/)
- [Slack message formatting and mentions](https://docs.slack.dev/messaging/formatting-message-text/)
- [Slack user groups](https://docs.slack.dev/reference/methods/usergroups.list/)
- [Java Slack SDK Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
