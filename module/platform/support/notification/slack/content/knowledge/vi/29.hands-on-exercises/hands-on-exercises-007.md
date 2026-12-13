# Tạo thông báo có nút nhận xử lý với xác minh quyền người thao tác

Trong bài thực hành này, bạn xây dựng một luồng thông báo incident trên Slack. Ứng dụng Java/Spring gửi Block Kit message tới channel vận hành với nút “Nhận xử lý”. Khi một kỹ sư bấm nút, Slack gửi interaction payload về backend. Backend xác thực request, xác định đúng workspace và người thao tác, kiểm tra quyền nhận incident trong dữ liệu nội bộ rồi mới cho phép claim. Nếu người bấm không có quyền, incident giữ nguyên trạng thái và người đó nhận phản hồi riêng. Nếu nhiều người bấm gần như cùng lúc, chỉ một người được claim thành công.

Bài tập kết hợp Slack Web API, Block Kit, Interactivity, bảo vệ Signing Secret, định tuyến theo installation, xác minh quyền, transaction, idempotency, ACK trong thời hạn Slack yêu cầu và cập nhật message sau khi xử lý. Mục tiêu là tạo cảnh báo đúng người nhận mà không cho phép một button click trở thành lối tắt vượt qua authorization của ứng dụng.

    flowchart TD
        A[Incident created] --> B[Resolve active Slack installation]
        B --> C[Post Block Kit message with button]
        C --> D[Slack user clicks button]
        D --> E[Verify Slack signature]
        E --> F[Resolve workspace and actor]
        F --> G[Check internal permission]
        G --> H{Authorized and incident open?}
        H -->|No| I[Persist rejection / already claimed]
        H -->|Yes| J[Atomic claim + outbox]
        I --> K[ACK within Slack deadline]
        J --> K
        K --> L[Worker sends follow-up]
        L --> M[Update original message or ephemeral response]

## 1. Kết quả cần xây dựng

Giả sử hệ thống hỗ trợ đang theo dõi incident INC-2081 của dịch vụ payments-api. Incident có mức độ SEV-2 và cần một người trực nhận xử lý. Ứng dụng gửi thông báo tới channel #support-on-call với nút “Nhận xử lý”.

Khi một người bấm nút:

- Backend xác nhận payload thực sự đến từ Slack bằng Signing Secret.
- Backend xác định installation/workspace mà message thuộc về.
- Backend lấy Slack user ID từ payload đã được xác thực.
- Backend ánh xạ Slack user sang principal nội bộ của đúng tenant.
- Backend kiểm tra người đó có quyền INCIDENT_ACKNOWLEDGE và incident vẫn đang OPEN.
- Nếu đủ quyền, backend claim incident trong transaction và ghi outbox để cập nhật message.
- Nếu không đủ quyền hoặc incident đã được người khác nhận, backend không thay đổi owner và gửi phản hồi riêng.
- Worker cập nhật message gốc để hiển thị người nhận xử lý và loại bỏ nút.

Kết quả mong muốn là message trong Slack phản ánh trạng thái thật trong hệ thống incident. Button chỉ khởi tạo yêu cầu; quyền được quyết định bởi backend.

## 2. Phạm vi và giả định của lab

Sử dụng:

- Java 17 trở lên và Spring Boot.
- Slack Java SDK để gọi Web API.
- Slack app đã được cài vào workspace thử nghiệm.
- Bot token có scope chat:write.
- Interactivity đã bật và Request URL trỏ tới endpoint HTTPS của ứng dụng.
- Signing Secret được lưu trong secret manager hoặc cấu hình bảo mật.
- Database có bảng incident, danh tính Slack, quyền responder và outbox.

Lab gửi message vào một channel vận hành đã cấu hình. Bot phải là thành viên channel đó. Nếu triển khai multi-tenant, mỗi tenant có Slack installation riêng; không dùng một bot token toàn cục cho mọi workspace.

Để giữ luồng dễ kiểm thử, ví dụ dùng database làm nguồn dữ liệu quyền. Nếu tổ chức quản lý lịch trực ở một dịch vụ khác, đồng bộ quyền cần thiết vào kho dữ liệu có thể tra cứu nhanh hoặc thiết kế bước authorization bất đồng bộ với trạng thái pending rõ ràng. Không gọi nhiều dịch vụ mạng tuần tự trong interaction handler.

## 3. Chuẩn bị Slack app

Trong Slack app dành cho môi trường phát triển:

1. Bật bot user.
2. Thêm bot token scope chat:write.
3. Cài app vào workspace thử nghiệm và authorize scope.
4. Mời bot vào channel #support-on-call.
5. Bật Interactivity & Shortcuts.
6. Đặt Request URL tới endpoint /slack/interactions của ứng dụng.
7. Lấy Signing Secret và lưu trong secret manager.
8. Khởi động ứng dụng qua HTTPS hoặc tunnel HTTPS dành cho phát triển.

Không commit bot token hoặc Signing Secret vào source control. Không dùng token production trong bài thực hành. Nếu thay đổi scope, cài đặt hoặc authorize lại app theo quy trình Slack rồi kiểm tra token của đúng installation.

## 4. Mô hình dữ liệu tối thiểu

Tạo các bảng hoặc entity tương đương:

| Entity | Trường chính | Mục đích |
|---|---|---|
| slack_installation | installation_id, tenant_id, team_id, bot_token_secret_ref, status | Liên kết tenant với Slack workspace và credential |
| slack_user_identity | installation_id, team_id, slack_user_id, principal_id, status | Ánh xạ Slack user sang tài khoản nội bộ |
| incident | incident_id, tenant_id, status, severity, title, service_name, acknowledged_by, acknowledged_at, version | Trạng thái nghiệp vụ và người nhận xử lý |
| incident_permission | principal_id, tenant_id, permission, valid_until, enabled | Quyền của người thao tác |
| slack_message_reference | incident_id, installation_id, channel_id, message_ts | Message gốc cần cập nhật |
| interaction_inbox | interaction_key, installation_id, slack_user_id, action_id, received_at, outcome | Ghi nhận action đã tiếp nhận |
| notification_outbox | job_id, interaction_key, job_type, payload_ref, status | Công việc follow-up sau ACK |

Một số quy tắc dữ liệu:

- Slack user ID chỉ có ý nghĩa trong workspace context; ánh xạ cùng installation/team.
- Incident phải thuộc tenant tương ứng với installation đã resolve.
- Permission phải gắn tenant và principal, không chỉ dựa vào việc user có mặt trong channel.
- Message reference lưu channel ID và message timestamp trả về từ Slack.
- Bot token chỉ lưu dưới dạng secret reference, không lưu plaintext trong incident hoặc outbox.
- Interaction key có unique constraint để chống tiếp nhận cùng một request nhiều lần.

Ví dụ trạng thái incident:

    OPEN
      -> ACKNOWLEDGED
      -> IN_PROGRESS
      -> RESOLVED

Chỉ cho phép claim từ OPEN trong lab này. Nếu incident đã ACKNOWLEDGED hoặc RESOLVED, thao tác mới không được ghi đè người nhận trước đó.

## 5. Tạo Block Kit message có nút

Thông báo nên có nội dung fallback text cho notification preview và blocks cho giao diện tương tác. Button có action_id ổn định để backend phân biệt loại thao tác. value chỉ mang khóa tham chiếu incident, không phải bằng chứng authorization.

Ví dụ Block Kit payload:

    {
      "channel": "C_SUPPORT_ON_CALL",
      "text": "Incident INC-2081 SEV-2 cần người nhận xử lý.",
      "blocks": [
        {
          "type": "section",
          "block_id": "incident_summary",
          "text": {
            "type": "mrkdwn",
            "text": "*Incident INC-2081*\n*Dịch vụ:* payments-api\n*Mức độ:* SEV-2\n*Trạng thái:* OPEN"
          }
        },
        {
          "type": "actions",
          "block_id": "incident_actions",
          "elements": [
            {
              "type": "button",
              "action_id": "acknowledge_incident",
              "text": {
                "type": "plain_text",
                "text": "Nhận xử lý"
              },
              "style": "primary",
              "value": "INC-2081"
            }
          ]
        }
      ]
    }

Trong ví dụ, channel ID là cấu hình đã resolve từ Slack installation; không hardcode channel name trong sender production. action_id dùng để dispatch handler. value là incident reference để backend tìm record, nhưng backend vẫn phải kiểm tra incident thuộc tenant nào và user có quyền gì.

Không đưa bot token, dữ liệu khách hàng nhạy cảm hoặc thông tin nội bộ không cần thiết vào button value. Không coi block_id hay action_id là secret; người dùng có thể nhìn thấy các giá trị này trong payload.

## 6. Gửi message bằng Slack Java SDK

Tách sender thành service nhận installation và destination đã được resolve. Ví dụ cấu trúc:

    @Service
    public class IncidentSlackNotifier {
        private final SlackMethodsClientFactory clientFactory;
        private final SlackInstallationService installations;
        private final IncidentDestinationResolver destinations;

        public SlackMessageReference notifyIncident(Incident incident) {
            SlackInstallation installation =
                installations.requireActiveForTenant(incident.tenantId());
            SlackDestination destination =
                destinations.requireEnabled(
                    installation.id(), "support-on-call");

            MethodsClient methods =
                clientFactory.forInstallation(installation.id());

            ChatPostMessageResponse response = methods.chatPostMessage(request ->
                request
                    .channel(destination.channelId())
                    .text("Incident " + incident.id() + " cần người nhận xử lý.")
                    .blocks(buildIncidentBlocks(incident))
            );

            if (!response.isOk()) {
                throw new SlackNotificationException(response.getError());
            }

            return new SlackMessageReference(
                incident.id(),
                installation.id(),
                response.getChannel(),
                response.getTs()
            );
        }
    }

Đây là skeleton; kiểu block builder và factory cần khớp phiên bản Slack Java SDK. Hàm buildIncidentBlocks tạo SectionBlock và ActionsBlock theo payload ở phần trước. Lưu channel và ts từ response thành công để worker có thể cập nhật đúng message.

Nếu Slack API timeout sau khi có thể đã nhận message, không tạo message mới ngay lập tức. Ghi trạng thái UNKNOWN và đối soát trước khi retry để tránh hai notification cho cùng incident.

## 7. Payload Slack gửi khi người dùng bấm nút

Với button trong Block Kit, Slack gửi interaction payload dạng form-encoded. Form field payload chứa JSON. Các trường quan trọng gồm:

| Trường | Ý nghĩa | Cách sử dụng |
|---|---|---|
| type | Loại interaction, ví dụ block_actions | Chỉ dispatch action được hỗ trợ |
| team.id | Workspace context | Resolve installation |
| user.id | Slack user đã bấm nút | Ánh xạ sang principal nội bộ |
| channel.id | Channel chứa message | Xác minh message reference |
| message.ts | Timestamp message gốc chứa button | Dùng để cập nhật chính message đó |
| actions[].action_id | ID của button | Chọn handler |
| actions[].value | Giá trị button gửi về | Lấy incident reference, sau đó validate |
| actions[].action_ts | Timestamp action | Ghi audit/dedup request |
| response_url | URL để gửi follow-up response | Xử lý như capability secret, không log |

Payload cũng có thể có container, trigger_id và message metadata. Không cần mọi trường cho bài lab. Chỉ chấp nhận payload có đủ team, user, channel, message reference và đúng action ID.

User ID trong payload đã được bảo vệ bởi Slack request signature, nhưng điều đó chỉ chứng minh Slack gửi payload. Nó không chứng minh user có quyền nhận incident theo quy tắc nghiệp vụ của ứng dụng.

## 8. Xác thực Slack signature trước khi parse payload

Backend phải xác thực X-Slack-Signature và X-Slack-Request-Timestamp trên raw request body. Không parse JSON rồi serialize lại trước khi kiểm tra chữ ký vì body bytes có thể thay đổi.

Quy trình xác thực:

1. Đọc raw body nguyên vẹn.
2. Lấy timestamp và signature từ HTTP headers.
3. Từ chối timestamp quá cũ theo cửa sổ chống replay, thường khoảng 5 phút.
4. Tạo base string theo định dạng v0:{timestamp}:{rawBody}.
5. Tính HMAC-SHA256 bằng Signing Secret.
6. So sánh chữ ký bằng constant-time comparison.
7. Chỉ khi hợp lệ mới decode form field payload và parse JSON.

Không dùng token legacy trong payload làm cơ chế xác thực chính. Không ghi Signing Secret, signature hoặc raw payload đầy đủ vào log.

## 9. Spring controller nhận interaction

Slack gửi form content type application/x-www-form-urlencoded. Controller phải giữ raw body để verifier dùng đúng bytes. Sau khi chữ ký hợp lệ, parser lấy giá trị payload và chuyển JSON thành DTO.

Ví dụ cấu trúc controller:

    @RestController
    @RequestMapping("/slack")
    public class SlackInteractionController {
        private final SlackSignatureVerifier signatureVerifier;
        private final SlackInteractionParser parser;
        private final SlackInteractionIngress ingress;

        @PostMapping(
            path = "/interactions",
            consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
        )
        public ResponseEntity<Void> receive(
            @RequestBody String rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature
        ) {
            if (!signatureVerifier.verify(rawBody, timestamp, signature)) {
                return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
            }

            SlackInteractionPayload payload =
                parser.parseFormPayload(rawBody);
            ingress.accept(payload);
            return ResponseEntity.ok().build();
        }
    }

Đây là skeleton. parser.parseFormPayload phải decode đúng form field payload, không parse toàn bộ raw form body như JSON. Signature verifier phải chạy trước parser. Nếu framework hoặc filter đã đọc body, dùng cơ chế request wrapper/cache body để verifier nhận đúng raw bytes.

Nếu ingress không thể persist interaction hoặc outbox, không trả ACK thành công. Giữ transaction ngắn và có timeout để handler phản hồi trong thời hạn Slack yêu cầu.

## 10. Xác định installation và tenant từ workspace

Sau khi payload hợp lệ, resolve installation bằng team ID trong payload và Slack app ID mà backend quản lý. Không lấy tenant ID từ button value hoặc một field do client tự gửi.

Ví dụ:

    SlackInstallation installation =
        installationRepository
            .findActiveByAppAndTeam(slackAppId, payload.team().id())
            .orElseThrow(UnknownSlackInstallationException::new);

    if (!installation.isActive()) {
        throw new InactiveSlackInstallationException();
    }

Tùy Slack Enterprise Grid và loại installation, cần giữ thêm enterprise context và team context theo cấu hình app. Không dùng tên workspace làm khóa. Nếu không tìm được installation duy nhất, dừng xử lý và ghi security/diagnostic event; không fallback sang token đầu tiên trong registry.

Sau khi resolve installation, kiểm tra incident ID từ action value có thuộc tenant của installation không. Một user của workspace A không được claim incident của tenant B bằng cách thay value.

## 11. Ánh xạ Slack user sang tài khoản nội bộ

Backend dùng user.id trong payload đã xác thực để tìm identity mapping. Mapping nên có installation/team context:

    Optional<SlackUserIdentity> identity =
        slackUserIdentityRepository
            .findActive(
                installation.id(),
                payload.team().id(),
                payload.user().id()
            );

Nếu không có mapping, người thao tác chưa được liên kết với tài khoản nội bộ. Không tự tạo principal có quyền từ Slack display name hoặc email trong payload. Yêu cầu user hoàn tất quy trình liên kết tài khoản đã được xác thực.

Sau khi có principal ID, kiểm tra tenant của principal trùng tenant của installation và incident. Việc user là thành viên Slack channel không tự động cấp quyền claim incident.

## 12. Xác minh quyền trước khi claim

Trong lab, chỉ principal có permission INCIDENT_ACKNOWLEDGE cho tenant và incident mới được nhận xử lý. Có thể lấy quyền từ:

- Vai trò responder/on-call hiện tại.
- Assignment cụ thể cho service hoặc incident.
- Nhóm vận hành được cấp quyền trong hệ thống nội bộ.
- Quy tắc escalation theo severity.

Ví dụ service:

    @Service
    public class IncidentAuthorizationService {
        private final IncidentPermissionRepository permissions;

        public boolean canAcknowledge(
            String tenantId,
            String principalId,
            Incident incident
        ) {
            if (!tenantId.equals(incident.tenantId())) {
                return false;
            }

            return permissions.existsActivePermission(
                tenantId,
                principalId,
                "INCIDENT_ACKNOWLEDGE",
                incident.serviceName()
            );
        }
    }

Đoạn code minh họa truy vấn quyền nội bộ. Không chỉ kiểm tra user có trong channel hay không. Không dùng button value, action_id hoặc block_id làm bằng chứng quyền. Với hệ thống có quyền theo lịch trực, kiểm tra lịch có hiệu lực tại thời điểm claim.

## 13. Thực hiện authorization và claim trong transaction

Không tách kiểm tra quyền và cập nhật incident thành hai thao tác không được bảo vệ. Nếu hai người cùng bấm, cả hai có thể đọc trạng thái OPEN rồi cùng nghĩ mình claim thành công.

Transaction cần:

1. Tải incident theo incident ID và tenant ID.
2. Xác minh installation active.
3. Ánh xạ Slack user sang principal.
4. Kiểm tra quyền INCIDENT_ACKNOWLEDGE.
5. Kiểm tra incident còn OPEN.
6. Thực hiện update có điều kiện OPEN -> ACKNOWLEDGED.
7. Ghi người nhận và thời điểm claim.
8. Ghi audit record.
9. Tạo outbox job để cập nhật Slack message.
10. Commit rồi mới ACK interaction.

Ví dụ conditional update:

    int updated = jdbcTemplate.update("""
        UPDATE incident
           SET status = 'ACKNOWLEDGED',
               acknowledged_by = ?,
               acknowledged_at = CURRENT_TIMESTAMP,
               version = version + 1
         WHERE incident_id = ?
           AND tenant_id = ?
           AND status = 'OPEN'
        """,
        principalId,
        incidentId,
        tenantId
    );

Nếu updated bằng 1, thao tác claim thành công. Nếu bằng 0, incident đã thay đổi hoặc không còn tồn tại trong tenant đó. Query cần nằm trong transaction cùng bước authorization, audit và outbox. Không giữ transaction mở trong khi gọi Slack API.

Nếu dùng JPA, có thể dùng optimistic locking với @Version hoặc repository update có điều kiện. Cần kiểm tra số hàng được cập nhật; không chỉ gọi save rồi giả định người bấm là owner.

## 14. Xử lý người không có quyền

Nếu user không có mapping hoặc thiếu permission:

- Không thay đổi incident status.
- Không ghi acknowledged_by.
- Ghi audit kết quả ACCESS_DENIED với actor và incident reference.
- Tạo follow-up job để gửi phản hồi riêng cho user.
- ACK interaction trong thời hạn Slack.

Phản hồi nên ngắn và không tiết lộ thông tin incident mà user không được xem. Ví dụ: “Bạn chưa được cấp quyền nhận xử lý incident này. Hãy liên hệ người trực hoặc quản trị viên.” Nếu user không có quyền xem incident, tránh lặp lại title, customer data hoặc severity trong phản hồi.

Có thể dùng response_url từ interaction để gửi ephemeral response. URL này là capability nhạy cảm: nếu cần đưa vào outbox, mã hóa khi lưu, đặt TTL ngắn, giới hạn quyền đọc và không ghi log. Một lựa chọn khác là dùng chat.postEphemeral với bot token đúng installation và user/channel đã xác minh.

## 15. ACK trong thời hạn Slack yêu cầu

Slack yêu cầu interaction được xác nhận trong khoảng 3 giây. Handler không nên chờ worker hoàn tất nghiệp vụ hoặc đợi Slack API follow-up.

Trong lab:

- Signature verification và parsing phải nhanh.
- Installation lookup và authorization dùng database/cache nội bộ có timeout ngắn.
- Claim transaction ghi incident, audit và outbox.
- Controller trả HTTP 200 sau khi transaction commit.
- Worker cập nhật Slack message sau ACK.

Nếu authorization phụ thuộc một dịch vụ bên ngoài chậm, không giữ request chờ vô hạn. Có thể persist action ở trạng thái PENDING_AUTHORIZATION, ACK sau commit, rồi worker xác minh quyền trước khi claim. Trong trường hợp này, tuyệt đối không đổi incident sang ACKNOWLEDGED trước khi authorization hoàn tất; người dùng chỉ nhận kết quả sau worker.

ACK có nghĩa ứng dụng đã tiếp nhận action theo giao thức, không có nghĩa incident đã được claim. Chỉ cập nhật UI thành “Đang xác minh” hoặc “Đã nhận” khi trạng thái backend tương ứng đã được commit.

## 16. Idempotency và chống bấm nhiều lần

Slack có thể gửi lại request trong điều kiện mạng hoặc người dùng bấm button nhiều lần. Mỗi click có thể có action timestamp riêng, vì vậy chỉ deduplicate theo action_ts là chưa đủ để ngăn hai người cùng claim incident.

Dùng hai lớp:

- Request-level dedup: unique key từ workspace, user, action ID và action timestamp hoặc interaction fingerprint đã chuẩn hóa.
- Business-level concurrency: conditional update chỉ cho phép một chuyển trạng thái OPEN -> ACKNOWLEDGED.

Khi request trùng đã được persist, trả ACK mà không tạo side effect lần nữa. Khi người thứ hai bấm sau khi người đầu đã claim, giữ nguyên owner và tạo phản hồi “Incident đã được nhận bởi người khác”.

Không dựa vào frontend disable button để bảo vệ nghiệp vụ. Button có thể vẫn hiển thị trên client cũ hoặc hai người có thể bấm cùng lúc.

## 17. Worker cập nhật message gốc sau khi claim

Sau khi transaction commit, worker đọc outbox job và cập nhật message ban đầu. Với message top-level, dùng channel ID và message.ts đã lưu. Không dùng response.ts của một message khác hoặc timestamp của action.

Trạng thái message sau khi claim có thể là:

    {
      "blocks": [
        {
          "type": "section",
          "text": {
            "type": "mrkdwn",
            "text": "*Incident INC-2081*\n*Trạng thái:* ACKNOWLEDGED\n*Người nhận:* responder-42"
          }
        }
      ]
    }

Worker gọi chat.update với channel ID và ts của message gốc, thay blocks cũ bằng blocks trạng thái mới. Khi cập nhật thành công, ghi message update attempt và hoàn tất outbox job. Nếu Slack trả 429, tôn trọng Retry-After; nếu timeout, đối soát message trước khi lặp.

Nếu message gốc nằm trong thread, chat.update vẫn cần timestamp của chính message cần sửa cùng channel ID. thread_ts dùng để gửi reply mới; nó không thay thế ts của message cần update.

## 18. Phản hồi riêng cho người không có quyền hoặc click muộn

Nếu authorization thất bại hoặc incident đã được claim, không sửa message chung thành “đã nhận” bởi user không có quyền. Gửi phản hồi ephemeral tới đúng actor.

Ví dụ response payload cho response_url:

    {
      "response_type": "ephemeral",
      "text": "Bạn chưa được cấp quyền nhận xử lý incident này."
    }

Đối với người click muộn:

    {
      "response_type": "ephemeral",
      "text": "Incident này đã được một responder khác nhận xử lý."
    }

Không gửi phản hồi vào channel chung nếu nó làm lộ thông tin hoặc gây nhiễu. Không đưa response_url vào metric hoặc log. Nếu URL hết hạn, có thể dùng chat.postEphemeral theo quyền và context đã xác minh; nếu cả hai cách follow-up thất bại, ghi trạng thái pending/failed để vận hành biết.

## 19. Phân loại kết quả action

Handler và worker nên dùng trạng thái rõ ràng:

| Kết quả | Ý nghĩa | Thay đổi incident? | Follow-up |
|---|---|---:|---|
| CLAIMED | User có quyền và claim thành công | Có | Update message gốc |
| ACCESS_DENIED | User không có quyền | Không | Ephemeral denial |
| ALREADY_CLAIMED | Incident đã được người khác nhận | Không | Ephemeral thông báo đã có owner |
| ALREADY_HANDLED | Incident đã resolved/closed | Không | Ephemeral thông báo trạng thái |
| UNKNOWN_USER | Slack user chưa được liên kết principal | Không | Hướng dẫn liên kết tài khoản |
| INVALID_INSTALLATION | Workspace/app không còn active | Không | Audit và alert vận hành |
| INVALID_ACTION | Action ID hoặc payload không được hỗ trợ | Không | Ghi nhận lỗi an toàn |
| FOLLOW_UP_RETRY | Claim đã commit nhưng Slack update lỗi tạm thời | Giữ trạng thái đã commit | Retry update, không claim lại |

Không rollback claim chỉ vì chat.update tạm thời thất bại. Trạng thái nghiệp vụ đã commit; worker chỉ retry phần cập nhật Slack message.

## 20. Kiểm thử quyền người thao tác

Viết unit test cho authorization service:

- Responder có permission trong đúng tenant được phép claim.
- User không có permission bị từ chối.
- Permission đã hết hạn bị từ chối.
- User mapping thuộc workspace khác bị từ chối.
- Incident thuộc tenant khác bị từ chối dù action value chứa đúng incident ID.
- User bị disable hoặc identity mapping bị revoke bị từ chối.
- Membership trong Slack channel nhưng không có permission nghiệp vụ vẫn bị từ chối.

Ví dụ:

    @Test
    void deniesUserWithoutIncidentPermission() {
        when(permissionRepository.existsActivePermission(
            "tenant-a",
            "principal-99",
            "INCIDENT_ACKNOWLEDGE",
            "payments-api"
        )).thenReturn(false);

        boolean allowed = authorization.canAcknowledge(
            "tenant-a",
            "principal-99",
            incident
        );

        assertThat(allowed).isFalse();
    }

Đây là test minh họa; tạo fixture incident và principal trong test setup. Test cần xác nhận service không thay đổi trạng thái incident khi authorization trả false.

## 21. Kiểm thử signature và payload

Controller tests:

- Signature hợp lệ và timestamp trong cửa sổ cho phép: tiếp tục parse.
- Signature sai: HTTP 401, không gọi ingress service.
- Timestamp quá cũ: bị từ chối.
- Raw body bị thay đổi một byte: signature không hợp lệ.
- Form thiếu payload field: từ chối request.
- JSON payload malformed: không tạo action job.
- Action ID không hỗ trợ: không gọi claim service.
- Team ID không có installation active: không gọi Slack sender.

Đặc biệt kiểm thử rằng verifier nhận raw body nguyên vẹn, không phải JSON đã deserialize/serialize lại. Dùng Signing Secret test riêng và không in giá trị này ra test log.

## 22. Kiểm thử hai người bấm cùng lúc

Tạo một incident OPEN và hai principal đều có quyền. Dùng hai thread/test transaction gọi claim gần như đồng thời.

Kết quả mong đợi:

- Chỉ một transaction cập nhật được status từ OPEN sang ACKNOWLEDGED.
- acknowledged_by chỉ chứa một principal.
- Chỉ một outbox job loại CLAIMED_MESSAGE_UPDATE được tạo.
- Request còn lại nhận ALREADY_CLAIMED.
- Không tạo hai ticket/assignment hoặc hai side effect nghiệp vụ.

Chạy test với database thật qua Testcontainers nếu dùng row lock, isolation level hoặc optimistic locking. Mock repository không đủ để chứng minh atomic update khi có race.

## 23. Kiểm thử worker và lỗi Slack API

Sau khi claim commit, worker cập nhật message gốc:

- Slack API thành công: outbox job COMPLETED.
- HTTP 429: retry theo Retry-After, giữ nguyên channel và message ts.
- HTTP 5xx: retry có giới hạn và backoff.
- Token revoked: dừng retry, đánh dấu integration cần reauthorization.
- Message đã bị xóa: không tạo message top-level thay thế một cách âm thầm.
- Timeout không rõ kết quả: đối soát message trước khi retry.
- Worker restart: outbox job còn lại được xử lý tiếp.

Nếu worker update message thất bại, incident vẫn giữ ACKNOWLEDGED trong database. UI có thể tạm thời hiển thị button cũ; lần click tiếp theo phải nhận ALREADY_CLAIMED và không được đổi owner.

## 24. Ma trận kiểm thử tổng hợp

| Nhóm | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Gửi message | Notification được tạo | Blocks có nút và fallback text |
| Signature | Signature hợp lệ | Payload được xử lý |
| Signature | Signature sai hoặc timestamp cũ | 401, không có side effect |
| Installation | Team ID khớp | Resolve đúng bot token/destination |
| Installation | Team ID không khớp | Từ chối, không fallback token |
| Identity | Slack user có mapping hợp lệ | Lấy đúng principal nội bộ |
| Identity | User chưa liên kết | UNKNOWN_USER, không claim |
| Authorization | Có INCIDENT_ACKNOWLEDGE | Có thể claim nếu incident OPEN |
| Authorization | Không có quyền | ACCESS_DENIED, incident không đổi |
| Authorization | Chỉ là channel member | Không tự động được claim |
| State | Incident đã ACKNOWLEDGED | ALREADY_CLAIMED |
| Concurrency | Hai user bấm cùng lúc | Chỉ một người claim |
| Idempotency | Cùng request được gửi lại | Không lặp side effect |
| ACK | Transaction commit nhanh | HTTP 200 trong deadline |
| Persistence | Database/outbox lỗi | Không ACK thành công |
| Follow-up | Slack update trả 429 | Retry theo Retry-After |
| Follow-up | Slack update timeout | Đối soát trước retry |
| Privacy | User không có quyền | Phản hồi ephemeral, không lộ chi tiết |

## 25. Tiêu chí nghiệm thu

Bài thực hành đạt yêu cầu khi:

- Ứng dụng gửi được Block Kit message có nút “Nhận xử lý” tới channel cấu hình.
- Button có action_id ổn định và value chỉ dùng làm reference.
- Endpoint xác thực signature trên raw body trước khi parse.
- Installation được resolve từ team/workspace đã xác minh.
- Slack user ID được ánh xạ sang principal nội bộ.
- Backend kiểm tra quyền INCIDENT_ACKNOWLEDGE trước khi claim.
- Người không có quyền không thể thay đổi incident và nhận phản hồi riêng.
- Hai người bấm đồng thời chỉ có một người được ghi nhận.
- Interaction được ACK trong thời hạn Slack yêu cầu sau khi dữ liệu đã persist.
- Worker cập nhật đúng message gốc và loại bỏ nút sau claim.
- Lỗi follow-up không làm lặp claim.
- Token, Signing Secret và response_url không xuất hiện trong log.

## 26. Bài mở rộng

Sau khi hoàn thành luồng cơ bản, có thể mở rộng:

1. Phân quyền theo lịch trực: chỉ người đang on-call hoặc backup responder mới được claim.
2. Claim có thời hạn: nếu người nhận không chuyển sang IN_PROGRESS trong thời gian quy định, incident được đưa lại hàng chờ theo policy.
3. Nút chuyển giao: người đang xử lý có thể chuyển incident cho responder khác sau khi kiểm tra quyền.
4. Thread activity: cập nhật tiến độ trong thread của incident bằng root thread_ts đã lưu.
5. Audit dashboard: hiển thị ai bấm, kết quả authorization, thời gian claim và lịch sử chuyển giao.
6. Multi-workspace: cài app vào hai workspace thử nghiệm và chứng minh action của workspace A không thể claim incident tenant B.

Khi mở rộng, giữ nguyên nguyên tắc: payload Slack cho biết ai đã thực hiện thao tác trong workspace nào; hệ thống nghiệp vụ quyết định người đó có quyền làm gì. Signature verification bảo vệ nguồn request, còn authorization, tenant isolation, transaction và idempotency bảo vệ hành động thực tế.
