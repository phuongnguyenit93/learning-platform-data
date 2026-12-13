# Phân biệt chữ ký hợp lệ với quyền thực hiện hành động nghiệp vụ

Một request Slack có chữ ký hợp lệ chứng minh request được tạo bằng Signing Secret của ứng dụng và nội dung không bị thay đổi sau khi ký. Nó không chứng minh người dùng đang thao tác có quyền thực hiện mọi hành động mà payload yêu cầu. Đây là hai quyết định bảo mật riêng: **xác thực request đến từ Slack** và **ủy quyền actor được phép làm gì trong hệ thống của bạn**.

Ví dụ, một thành viên bấm nút trong message của Slack app. Chữ ký callback hợp lệ chứng minh Slack gửi callback đó và payload còn nguyên vẹn. Nhưng ứng dụng vẫn phải kiểm tra người bấm có quyền đóng incident hay không, incident có thuộc workspace/tenant của họ không, trạng thái hiện tại có cho phép đóng không và thao tác có cần phê duyệt bổ sung không.

Trong module SUPPORT_NOTIFICATION_SLACK, hãy coi chữ ký Slack là lớp xác thực đầu vào. Sau đó, server phải tự xác định installation, workspace, actor, resource và action rồi áp dụng policy nghiệp vụ. Không để một chữ ký hợp lệ trở thành quyền quản trị mặc định.

## 1. Xác thực request và ủy quyền nghiệp vụ giải quyết hai câu hỏi khác nhau

Hai câu hỏi cần được trả lời độc lập:

- **Authentication / request verification:** Request có thực sự đến từ Slack app đã cấu hình và phần body có còn nguyên vẹn không?
- **Authorization:** Actor hoặc ngữ cảnh nghiệp vụ được xác thực có được phép thực hiện action này trên resource này không?

Ví dụ một Slack interaction gửi payload có user U123, channel C456, action close_incident và value INC-9001. Nếu chữ ký đúng, ứng dụng có thể tin rằng Slack đã gửi đúng payload đó. Tuy nhiên, U123 có thể chỉ là thành viên thông thường, không thuộc nhóm trực sự cố và không có quyền đóng incident INC-9001.

| Kiểm tra | Điều nó chứng minh | Điều nó không chứng minh |
|---|---|---|
| Slack request signature hợp lệ | Request được ký bằng Signing Secret tương ứng; raw body không bị sửa sau khi ký | Người dùng có quyền quản trị hoặc được phép chạy business action |
| Request timestamp còn mới | Request nằm trong cửa sổ thời gian chấp nhận | Request chưa từng được gửi hoặc xử lý trước đó |
| team_id / enterprise_id khớp installation | Request được gắn với installation/workspace đã cấu hình | Actor có quyền trên mọi resource trong workspace |
| OAuth scope đã được cấp | Slack app có capability gọi một số API method | Người bấm nút được phép yêu cầu ứng dụng thực hiện action |
| Actor có role phù hợp trong database | Actor có quyền theo policy của ứng dụng | Slack app có đủ OAuth scope để thực hiện thao tác outbound |
| Channel nằm trong allowlist | Route được ứng dụng cho phép | Nội dung message hoặc hành động nghiệp vụ luôn hợp lệ |

Không gộp tất cả thành một boolean isValid. Nên có các bước và kết quả riêng để log, kiểm thử và xử lý lỗi chính xác.

## 2. Chữ ký Slack bảo vệ điều gì?

Với HTTP Request URL, Slack gửi các header như:

- X-Slack-Signature: chữ ký HMAC của request.
- X-Slack-Request-Timestamp: Unix timestamp được dùng trong chuỗi ký.
- X-Slack-Retry-Num và X-Slack-Retry-Reason: metadata khi Slack retry một event, nếu có.

Signing Secret được tạo cho Slack app. Ứng dụng nhận secret từ secret manager hoặc cấu hình được bảo vệ, rồi tính chữ ký trên raw request body và timestamp. Cách tính phổ biến theo Slack:

1. Tạo chuỗi cơ sở v0:{timestamp}:{raw_body}.
2. Tính HMAC-SHA256 bằng Signing Secret.
3. Mã hóa digest thành chuỗi hexadecimal.
4. Thêm tiền tố v0= để tạo chữ ký kỳ vọng.
5. So sánh với X-Slack-Signature theo cách constant-time.

Chữ ký bảo vệ tính toàn vẹn của request và xác thực nguồn theo secret đã chia sẻ. Nếu attacker sửa user_id, channel_id, action_id hoặc nội dung body, chữ ký sẽ không còn khớp.

Tuy vậy, chữ ký không mã hóa payload. Request body vẫn có thể được đọc bởi hệ thống trung gian hoặc log nếu hạ tầng xử lý sai. Dùng HTTPS, kiểm soát log và bảo vệ dữ liệu vẫn cần thiết.

Signing Secret cũng không phải Bot Token. Signing Secret dùng để xác minh request inbound; Bot Token dùng để gọi Slack Web API outbound. App-level token dùng cho các capability cấp ứng dụng như mở kết nối Socket Mode. Incoming Webhook URL là credential cho một đích gửi cụ thể. Không thay thế các loại credential này cho nhau.

## 3. Xác minh trên raw body trước khi parse hoặc thay đổi dữ liệu

Chữ ký được tính trên raw body. Nếu ứng dụng parse JSON rồi serialize lại, thứ tự field, khoảng trắng, escape hoặc encoding có thể thay đổi và tạo ra chuỗi byte khác. Vì vậy, hãy xác minh chữ ký trước khi biến đổi body.

Quy trình HTTP an toàn:

1. Giới hạn kích thước request body.
2. Đọc raw bytes đúng một lần.
3. Kiểm tra request timestamp có thể parse và nằm trong cửa sổ thời gian chấp nhận.
4. Tính HMAC từ raw body và timestamp nhận được.
5. So sánh chữ ký bằng constant-time comparison.
6. Chỉ sau khi xác minh thành công mới parse JSON/form payload và đọc các trường nghiệp vụ.

Không log raw body hoặc chữ ký đầy đủ khi request thất bại. Diagnostic có thể ghi lý do chung như invalid_signature, stale_timestamp hoặc malformed_request, kèm correlation ID nội bộ.

### Ví dụ Java xác minh HMAC

Ví dụ dưới đây dùng JDK Mac và MessageDigest. Signing Secret được inject từ secret store; không hardcode trong source code.

~~~java
public final class SlackSignatureVerifier {
    private static final String VERSION = "v0";
    private static final Duration MAX_CLOCK_SKEW = Duration.ofMinutes(5);

    private final SecretProvider secretProvider;
    private final Clock clock;

    public SlackSignatureVerifier(
            SecretProvider secretProvider,
            Clock clock) {
        this.secretProvider = secretProvider;
        this.clock = clock;
    }

    public boolean isValid(
            byte[] rawBody,
            String timestampHeader,
            String signatureHeader) {
        if (rawBody == null
                || timestampHeader == null
                || signatureHeader == null) {
            return false;
        }

        final long requestEpochSeconds;
        try {
            requestEpochSeconds = Long.parseLong(timestampHeader);
        } catch (NumberFormatException exception) {
            return false;
        }

        final Instant requestTime;
        try {
            requestTime = Instant.ofEpochSecond(requestEpochSeconds);
        } catch (DateTimeException exception) {
            return false;
        }
        Duration age = Duration.between(requestTime, clock.instant()).abs();

        if (age.compareTo(MAX_CLOCK_SKEW) > 0) {
            return false;
        }

        if (!signatureHeader.startsWith(VERSION + "=")) {
            return false;
        }

        byte[] expected = calculateSignature(
                secretProvider.currentSigningSecret(),
                timestampHeader,
                rawBody);

        byte[] received = signatureHeader.getBytes(StandardCharsets.US_ASCII);
        if (received.length != expected.length) {
            return false;
        }
        return MessageDigest.isEqual(expected, received);
    }

    private byte[] calculateSignature(
            String signingSecret,
            String timestamp,
            byte[] rawBody) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            SecretKeySpec key = new SecretKeySpec(
                    signingSecret.getBytes(StandardCharsets.UTF_8),
                    "HmacSHA256");
            mac.init(key);

            mac.update((VERSION + ":" + timestamp + ":")
                    .getBytes(StandardCharsets.UTF_8));
            byte[] digest = mac.doFinal(rawBody);

            String expected = VERSION + "=" + HexFormat.of().formatHex(digest);
            return expected.getBytes(StandardCharsets.US_ASCII);
        } catch (GeneralSecurityException exception) {
            throw new IllegalStateException(
                    "Could not calculate Slack request signature",
                    exception);
        }
    }
}
~~~

Đây là ví dụ khung; cần import Mac, SecretKeySpec, MessageDigest, HexFormat, StandardCharsets, GeneralSecurityException, DateTimeException, Clock, Duration, Instant và các kiểu liên quan. HexFormat có từ Java 17. Nếu dự án dùng Java cũ hơn, thay bằng encoder hexadecimal phù hợp.

Cửa sổ năm phút giúp từ chối request cũ theo hướng dẫn xác minh của Slack. Đồng hồ server cần được đồng bộ bằng NTP. Không mở rộng cửa sổ chỉ để che lỗi clock drift.

So sánh constant-time chỉ có ý nghĩa khi hai giá trị đã được chuẩn hóa đúng định dạng. Ví dụ này so sánh chuỗi ASCII có tiền tố v0=. Không dùng String.equals() cho chữ ký. Cũng cần giới hạn độ dài header để tránh request bất thường gây tiêu tốn tài nguyên.

## 4. Chống replay: timestamp mới không thay thế idempotency

Một request có chữ ký hợp lệ có thể bị gửi lại trong cửa sổ năm phút nếu ai đó lấy được request đã ký. Timestamp chỉ hạn chế replay cũ; nó không chứng minh request chưa từng được xử lý.

Với Events API, dùng event_id làm khóa dedup. Với slash command hoặc interactive callback, payload không nhất thiết có cùng một event_id; cần chọn khóa idempotency theo loại tương tác, ví dụ action_ts cho block action hoặc operation ID do server phát hành trước đó. Không dùng request timestamp làm idempotency key.

Cơ chế cần có:

- Unique constraint trong database cho khóa xử lý.
- Thời gian lưu dedup record phù hợp với retry/replay window và nghiệp vụ.
- State transition có điều kiện để không chạy lại action đã hoàn tất.
- Với hành động có tác động bên ngoài, tạo delivery/outbox record riêng.
- Không chỉ lưu nonce trong bộ nhớ của một pod.

Ví dụ hai request giống nhau đến hai instance cùng lúc. Cả hai đều vượt qua kiểm tra chữ ký. Nếu ứng dụng chỉ kiểm tra một ConcurrentHashMap, mỗi pod có map riêng và cả hai đều có thể thực hiện action. Unique constraint trong database là lớp bảo vệ dùng chung.

Chữ ký hợp lệ không phải idempotency key. Chống replay và chống xử lý lặp phải được thiết kế riêng.

## 5. Xác định đúng Slack installation trước khi quyết định quyền

Một ứng dụng có thể được cài vào nhiều workspace hoặc Enterprise Grid. Không nên lấy team_id trong payload rồi tùy ý dùng nó để chọn bất kỳ token nào trong hệ thống.

Hãy resolve installation theo thông tin đã xác minh và đối chiếu với cấu hình nội bộ:

- api_app_id phải khớp Slack app mà endpoint đang phục vụ.
- team_id phải ánh xạ tới installation đã lưu.
- Với Enterprise Grid, kiểm tra enterprise_id và quan hệ workspace/organization theo mô hình cài đặt.
- Token phải thuộc đúng installation và đúng Slack app.
- Installation phải còn active; token đã revoke hoặc installation đã bị gỡ cần bị chặn.
- Nếu payload thiếu một trường theo loại event, dùng quy tắc resolve dành riêng cho event đó; không tự suy đoán tenant.

Một kiểu resolver:

~~~java
public interface SlackInstallationResolver {
    Optional<SlackInstallation> resolve(
            String apiAppId,
            String enterpriseId,
            String teamId);
}

public record SlackInstallation(
        String installationId,
        String apiAppId,
        String enterpriseId,
        String teamId,
        String tenantId,
        String botUserId,
        Set<String> grantedBotScopes,
        InstallationStatus status) {

    public boolean isActive() {
        return status == InstallationStatus.ACTIVE;
    }
}
~~~

Không dùng token nhận từ request body, query parameter hoặc form field để gọi Slack API. Request inbound không được quyền chọn credential outbound. Token phải được lấy từ installation đã xác thực và lưu trong secret store hoặc encrypted credential store.

Nếu api_app_id hoặc workspace mapping không khớp, dừng trước khi chạy business action. Ghi diagnostic an toàn và không thử token của workspace khác.

## 6. OAuth scopes của app không phải quyền của người dùng

OAuth scopes mô tả Slack app được Slack cho phép thực hiện những API capability nào. Ví dụ, chat:write cho phép app gửi message theo quyền đã cấp. Scope đó không biến mọi thành viên workspace thành người có quyền yêu cầu app gửi thông tin bí mật hoặc đóng incident.

Có ba lớp quyền riêng:

| Lớp quyền | Ví dụ | Nơi kiểm tra |
|---|---|---|
| Slack app capability | App có chat:write hoặc scope đọc event cần thiết | Installation record và Slack API response |
| Slack workspace context | Bot có trong channel, app được cài trong workspace phù hợp | Slack installation, membership và API |
| Business authorization | Actor là incident commander và được phép đóng incident cụ thể | Database/authorization service của ứng dụng |

Ví dụ, bot token có chat:write và bot có mặt trong #incident-ops. Điều đó cho phép app đăng message vào channel theo capability Slack cấp. Nó không chứng minh user bấm nút Resolve có quyền đóng incident.

Ngược lại, actor có quyền nghiệp vụ nhưng app thiếu OAuth scope hoặc bot không ở trong channel thì thao tác outbound vẫn có thể thất bại. Cần cả hai điều kiện: actor được phép theo policy của ứng dụng và app có capability Slack cần thiết.

Không tin scope do client gửi hoặc một field tự khai trong payload. Lưu scope được cấp từ OAuth installation flow và cập nhật theo quy trình reauthorization. Khi Slack trả missing_scope, xử lý như lỗi capability của app; không nâng quyền actor để sửa lỗi đó.

## 7. Xác thực actor rồi mới kiểm tra quyền nghiệp vụ

Sau khi xác minh chữ ký và resolve installation, xác định actor từ trường Slack tương ứng với loại payload:

- Slash command: user_id, team_id, channel_id.
- Block action: user.id, team.id, thông tin container/message.
- View submission: user.id, team.id, view metadata.
- Events API: user/actor nằm trong event object tùy event type.
- Shortcut: actor và context nằm trong callback payload.

Không phải event nào cũng có actor là con người. Một số event do hệ thống, bot hoặc thay đổi workspace tạo ra. Với event không có actor, policy phải cho phép đúng loại system event và không tự gán một user giả.

Ánh xạ Slack user ID sang danh tính ứng dụng:

~~~java
public interface ActorDirectory {
    Optional<BusinessActor> findActiveActor(
            String tenantId,
            String slackUserId);
}

public record BusinessActor(
        String actorId,
        String tenantId,
        Set<String> roles,
        boolean active) {
}
~~~

Không dùng display name, email hoặc username do payload cung cấp làm khóa định danh chính. Slack user ID gắn với workspace là dữ liệu phù hợp hơn để ánh xạ; ứng dụng vẫn cần xử lý việc user bị deactivate, rời workspace hoặc thay đổi liên kết tài khoản.

Nếu không tìm thấy actor đang active trong tenant tương ứng, từ chối business action. Có thể cho phép các event thông báo thụ động được ghi nhận mà không cần actor, nhưng policy phải nêu rõ trường hợp đó.

## 8. Kiểm tra quyền trên đúng resource và action

Chỉ kiểm tra role chung là chưa đủ. Một người có role ON_CALL có thể được phép xử lý incident thuộc nhóm dịch vụ mình phụ trách, nhưng không có quyền thay đổi billing hoặc truy cập incident của tenant khác.

Authorization decision nên xét ít nhất:

1. Actor: ai đang yêu cầu?
2. Tenant/workspace: actor thuộc tổ chức nào?
3. Action: muốn thực hiện hành động gì?
4. Resource: hành động tác động lên đối tượng nào?
5. Context: trạng thái resource, mức độ nghiêm trọng, thời gian trực, quy tắc phê duyệt.
6. App capability: Slack installation có đủ quyền thực hiện bước Slack API tiếp theo không?

Ví dụ service:

~~~java
public AuthorizationDecision authorize(
        BusinessActor actor,
        Incident incident,
        IncidentAction action) {

    if (!actor.active()) {
        return AuthorizationDecision.deny("ACTOR_INACTIVE");
    }

    if (!actor.tenantId().equals(incident.tenantId())) {
        return AuthorizationDecision.deny("TENANT_MISMATCH");
    }

    if (!incident.isActionAllowed(action)) {
        return AuthorizationDecision.deny("INVALID_STATE_TRANSITION");
    }

    if (action == IncidentAction.CLOSE
            && !actor.roles().contains("INCIDENT_COMMANDER")) {
        return AuthorizationDecision.deny("ROLE_REQUIRED");
    }

    return AuthorizationDecision.allow();
}
~~~

Đây là ví dụ minh họa; policy thực tế nên nằm trong service/domain layer, không nhúng toàn bộ luật vào controller. Cần dùng dữ liệu resource được tải từ database theo tenant đã resolve, không tin incident_id, tenant_id hoặc trạng thái do payload tự khai.

Ngay cả khi action được gọi từ Slack channel nội bộ, không nên suy luận người đăng trong channel này là admin. Channel membership có thể là một điều kiện bổ sung, nhưng không thay thế authorization nghiệp vụ.

## 9. Payload của button, modal và slash command vẫn có dữ liệu do người dùng kiểm soát

Chữ ký hợp lệ chứng minh Slack gửi callback, nhưng nhiều giá trị bên trong callback ban đầu do ứng dụng hoặc người dùng cung cấp:

- value của button có thể chứa resource ID hoặc một chuỗi do ứng dụng tạo trước đó.
- private_metadata của modal là dữ liệu ứng dụng đưa vào view, nhưng vẫn phải kiểm tra lại khi nhận submission.
- Text của slash command do người dùng nhập.
- selected_option.value và input field có thể chứa giá trị do người dùng chọn hoặc nhập.
- response_url và trigger_id là các giá trị nhạy cảm theo khả năng sử dụng; không log hoặc phát tán chúng.

Không coi value=admin hoặc private_metadata chứa approved=true là bằng chứng quyền đã được cấp. Người dùng có thể thao tác lại payload cũ hoặc gửi một tương tác hợp lệ trong ngữ cảnh không còn phù hợp.

Với action có tác động lớn, dùng server-side state:

- Lưu operation ID hoặc approval record trong database.
- Button chỉ mang một reference ngẫu nhiên hoặc ID không chứa quyền.
- Khi callback tới, tải operation từ database và kiểm tra trạng thái, tenant, actor, expiry và quyền.
- Đánh dấu operation đã dùng trong cùng transaction với việc tạo business command.
- Không tin một boolean approved hoặc role name từ payload.

Một token/reference khó đoán giúp giảm khả năng đoán resource, nhưng không thay thế authorization. ID có tính bí mật không phải cơ chế phân quyền.

## 10. Ví dụ luồng xử lý Block Kit action an toàn

Giả sử Slack message có nút Đóng incident. Callback chứa action ID và giá trị tham chiếu tới incident. Luồng xử lý nên như sau:

~~~mermaid
sequenceDiagram
    participant Slack
    participant API as Spring callback endpoint
    participant Verifier as Signature verifier
    participant Install as Installation resolver
    participant Auth as Authorization service
    participant DB as Database
    participant Worker as Outbox worker

    Slack->>API: block_actions payload
    API->>Verifier: Verify raw body + timestamp
    Verifier-->>API: Valid signature
    API->>Install: Resolve app + workspace installation
    Install-->>API: Active installation
    API->>DB: Resolve actor and incident reference
    API->>Auth: Authorize actor/action/resource
    Auth-->>API: Allow or deny
    alt Allowed
        API->>DB: Insert idempotent command/outbox
        DB-->>API: Commit
        API-->>Slack: Acknowledge interaction
        Worker->>DB: Claim command
        Worker->>DB: Apply incident transition
    else Denied
        API-->>Slack: Safe denial response
    end
~~~

Controller chỉ điều phối bước xác minh và tạo command. Business service thực hiện transition với điều kiện trạng thái hiện tại để chống race. Nếu hai người cùng bấm Đóng, chỉ một transaction được phép chuyển incident từ OPEN sang CLOSED; request thứ hai nhận kết quả đã được xử lý hoặc trạng thái không còn hợp lệ.

Không gửi nội dung nhạy cảm trong phản hồi lỗi cho người không có quyền. Có thể trả thông báo chung Bạn không được phép thực hiện thao tác này và ghi lý do chi tiết trong audit log có kiểm soát quyền truy cập.

## 11. Mẫu service authorization cho Slack command

Với slash command, sau khi xác minh signature, hãy parse team_id, user_id, channel_id, command và text. Text là input người dùng, không phải câu lệnh đáng tin cậy.

Ví dụ:

~~~java
public CommandResult handleCloseCommand(
        VerifiedSlackRequest request,
        String incidentReference) {

    SlackInstallation installation = installations
            .resolve(request.apiAppId(),
                    request.enterpriseId(),
                    request.teamId())
            .filter(SlackInstallation::isActive)
            .orElseThrow(UnknownInstallationException::new);

    BusinessActor actor = actorDirectory
            .findActiveActor(
                    installation.tenantId(),
                    request.userId())
            .orElseThrow(UnknownActorException::new);

    Incident incident = incidentRepository
            .findByTenantAndReference(
                    installation.tenantId(),
                    incidentReference)
            .orElseThrow(ResourceNotFoundException::new);

    AuthorizationDecision decision = authorizationService.authorize(
            actor,
            incident,
            IncidentAction.CLOSE);

    if (!decision.allowed()) {
        audit.denied(request, incident, decision.reason());
        return CommandResult.denied();
    }

    return commandService.closeIdempotently(
            request.interactionKey(),
            actor.actorId(),
            incident.id());
}
~~~

VerifiedSlackRequest chỉ nên được tạo sau khi verifier xác thực thành công; không cho controller hoặc service nghiệp vụ tự tạo từ arbitrary map. interactionKey cần được xây theo hợp đồng payload cụ thể và có unique constraint. Không lấy text command làm idempotency key vì người dùng có thể gửi hai yêu cầu hợp lệ giống nhau vào hai thời điểm khác nhau.

Nếu slash command kích hoạt tác vụ dài, phản hồi ACK ngay trong thời hạn Slack yêu cầu và đẩy công việc vào queue/outbox. Trước khi worker thực hiện tác vụ, có thể cần kiểm tra lại authorization nếu quyền actor hoặc trạng thái resource có thể thay đổi trong lúc chờ.

## 12. Quyền Slack app và quyền ứng dụng cần được kiểm tra lại ở thời điểm thực hiện

Có thể có khoảng thời gian giữa callback và lúc worker xử lý. Trong khoảng đó:

- Người dùng bị gỡ khỏi nhóm trực.
- Incident được người khác đóng.
- Workspace gỡ app hoặc revoke token.
- Bot bị remove khỏi channel.
- Role hoặc policy thay đổi.
- Approval đã hết hạn.

Với hành động quan trọng, worker nên revalidate các điều kiện thay đổi được trước khi commit side effect. Không chỉ tin quyết định authorization từ vài phút trước nếu resource có thể đã thay đổi.

Tuy nhiên, không phải mọi policy đều cần kiểm tra hai lần. Hãy xác định snapshot nào được chấp nhận tại thời điểm nhận request và điều kiện nào bắt buộc phải đúng tại thời điểm thực thi. Ví dụ, quyền xem một thông báo có thể được quyết định lúc nhận; quyền đóng incident nên kiểm tra lại trạng thái incident trong transaction thực hiện.

Dùng transaction và optimistic locking/version để tránh hai worker cùng áp dụng một transition. Authorization và state transition nên gắn với resource version hoặc điều kiện cập nhật phù hợp.

## 13. Bảo vệ credential theo đúng vai trò

Các credential Slack có quyền và vòng đời khác nhau:

| Credential | Mục đích | Bảo vệ |
|---|---|---|
| Signing Secret | Xác minh request HTTP inbound | Secret manager, hạn chế đọc, rotation |
| Bot/User OAuth Token | Gọi Slack Web API | Mã hóa khi lưu, scope tối thiểu, gắn installation |
| App-level Token | Capability cấp app như Socket Mode | Secret manager, scope tối thiểu, không gửi cho client |
| Incoming Webhook URL | Gửi message tới channel đã cấu hình | Xem như bearer secret, không log, rotate/revoke khi lộ |
| OAuth state | Chống CSRF trong installation flow | Sinh ngẫu nhiên, ràng buộc session và dùng một lần |
| response_url / trigger_id | Phản hồi interaction hoặc mở view theo thời hạn | Không log, không lưu lâu hơn nhu cầu |

Không lưu tất cả credential trong một cột slack_token chung mà không có loại, installation và metadata. Cần biết credential thuộc app nào, workspace nào, loại nào, scope nào và trạng thái rotation ra sao.

Không gửi credential xuống browser hoặc mobile client. Backend giữ token và thực hiện API call thay cho người dùng. Khi ghi log, che hoàn toàn token và webhook URL; không chỉ che một phần nếu phần còn lại có thể được sử dụng.

## 14. OAuth installation flow cũng cần xác minh state và tenant

Khi người dùng cài Slack app, OAuth callback phải được ràng buộc với yêu cầu cài đặt ban đầu:

- Tạo state ngẫu nhiên có entropy đủ mạnh.
- Lưu state cùng browser session, người khởi tạo, tenant dự kiến và thời hạn.
- So sánh state khi callback trở về và đánh dấu đã dùng để chống replay.
- Kiểm tra api_app_id, team/enterprise và installation trả về có phù hợp với yêu cầu không.
- Lưu token và scopes gắn với installation đúng.
- Không cho callback chọn tenant tùy ý bằng query parameter không được xác thực.
- Xử lý reinstallation hoặc scope change bằng version/updated timestamp và audit.

Nếu một người dùng có quyền cài app vào workspace A nhưng không có quyền kết nối workspace B với tenant khác, OAuth callback không được tự động gán token vào tenant B chỉ vì team_id xuất hiện trong response. Cần policy liên kết workspace-to-tenant và người thực hiện installation.

OAuth state chống CSRF cho flow OAuth; nó không thay thế Slack request signature cho các request Events API hoặc interaction sau này.

## 15. Phân biệt lỗi chữ ký, lỗi installation, lỗi scope và lỗi business authorization

Không trả một thông báo Forbidden cho mọi trường hợp. Các lớp lỗi khác nhau cần cách xử lý khác nhau:

| Lỗi | Ví dụ | Hành động |
|---|---|---|
| Request verification | invalid_signature, stale_timestamp | Từ chối trước khi parse/dispatch nghiệp vụ; điều tra cấu hình hoặc request giả |
| Installation | unknown_app, workspace_not_installed, installation_revoked | Không chọn token; yêu cầu cài đặt/ủy quyền lại |
| OAuth capability | missing_scope, bot không ở channel | Điều chỉnh scope/membership và reauthorize |
| Actor identity | unknown_actor, actor_inactive | Từ chối action; cập nhật liên kết tài khoản nếu phù hợp |
| Business authorization | ROLE_REQUIRED, TENANT_MISMATCH | Từ chối action và audit |
| Resource/state | RESOURCE_NOT_FOUND, INVALID_STATE_TRANSITION | Không áp dụng transition; thông báo trạng thái an toàn |
| Duplicate/replay | ALREADY_ACCEPTED, ALREADY_PROCESSED | ACK/return kết quả trước đó, không chạy lại side effect |

Không retry lỗi chữ ký, role hoặc tenant mismatch như lỗi mạng. Không đổi business authorization thành missing_scope; Slack scope là quyền của app, business role là quyền của actor.

## 16. Audit log phải ghi cả quyết định allow và deny

Với action có tác động nghiệp vụ, audit record nên trả lời:

- Ai yêu cầu action?
- Request thuộc Slack app/installation/workspace nào?
- Action và resource là gì?
- Quyết định allow/deny và policy reason nào?
- Resource version trước/sau là bao nhiêu?
- Request/event/interaction ID nào liên kết với quyết định?
- Thời điểm, correlation ID và worker nào thực hiện?

Không lưu raw Signing Secret, token, webhook URL hoặc toàn bộ payload. Actor ID và resource ID cũng có thể là dữ liệu nhạy cảm theo chính sách của tổ chức; áp dụng quyền truy cập và retention phù hợp.

Ví dụ record:

~~~json
{
  "decisionId": "authz-01JQ8N4M",
  "apiAppId": "A0123456789",
  "installationId": "inst-ops-prod",
  "teamId": "T0123456789",
  "actorId": "user-482",
  "action": "INCIDENT_CLOSE",
  "resourceType": "INCIDENT",
  "resourceId": "inc-9001",
  "decision": "DENY",
  "reasonCode": "ROLE_REQUIRED",
  "correlationId": "evt-01JQ8N4M",
  "decidedAt": "2026-12-13T10:20:00Z"
}
~~~

Record là dữ liệu audit nội bộ minh họa, không phải Slack payload. Lưu reason code ổn định và summary đã làm sạch. Không đưa nội dung message, secret hoặc thông tin không cần thiết vào audit.

Audit cả allow lẫn deny giúp phát hiện app bị lạm dụng, role mapping sai hoặc một nhóm người dùng liên tục thử action không được phép. Đảm bảo audit append-only hoặc có kiểm soát sửa/xóa phù hợp.

## 17. Ngăn confused deputy và channel/tenant injection

Slack app thường có quyền rộng hơn một user cụ thể. Nếu backend dùng bot token để thực hiện mọi yêu cầu mà không kiểm tra actor, app có thể trở thành confused deputy: người dùng lợi dụng quyền của app để truy cập hoặc thay đổi dữ liệu mà họ không có quyền.

Các nguyên tắc giảm rủi ro:

- Resolve tenant từ installation đã lưu, không lấy tenant ID do người dùng nhập.
- Resolve resource bằng cả tenant ID và resource reference.
- Chỉ gửi tới channel nằm trong route/allowlist được cấu hình.
- Không cho callback truyền arbitrary channel ID rồi backend gửi dữ liệu nhạy cảm tới đó.
- Không dùng quyền của bot để đọc dữ liệu vượt quá policy của actor.
- Với command quản trị, kiểm tra role và approval server-side.
- Tách service account/bot token theo môi trường và workspace nếu cần giới hạn blast radius.

Ví dụ, người dùng sửa channel_id trong một input không được phép khiến app gửi báo cáo khách hàng sang channel khác. Dù payload callback đã được Slack ký, nếu trường đó do user-controlled input hoặc được app render từ dữ liệu không tin cậy, backend vẫn phải validate destination.

Allowlist channel nên dùng logical key như INCIDENT_ALERTS_PROD rồi resolve sang channel ID đã được admin cấu hình cho installation. Không dùng raw channel ID do client gửi làm route duy nhất.

## 18. Kiểm thử xác thực và authorization độc lập

Không chỉ test trường hợp chữ ký hợp lệ và response 200. Tách unit test cho signature verifier, installation resolver và authorization policy, sau đó kiểm thử tích hợp toàn luồng.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Signature đúng, timestamp trong cửa sổ | Request qua lớp verification |
| Body bị sửa sau khi ký | Signature không hợp lệ |
| Timestamp quá cũ hoặc quá xa tương lai | Từ chối request |
| Signature sai format hoặc thiếu header | Từ chối an toàn |
| Chữ ký đúng nhưng api_app_id không thuộc endpoint | Từ chối installation |
| team_id không ánh xạ installation | Không lấy token của workspace khác |
| Installation bị revoke | Không thực hiện Slack API call |
| App thiếu OAuth scope | Ghi lỗi capability, không nâng business role |
| Actor không có trong directory | Từ chối action cần actor |
| Actor inactive hoặc không thuộc tenant | Từ chối action |
| Actor có role nhưng resource thuộc tenant khác | Từ chối tenant mismatch |
| Actor có quyền nhưng resource đã đóng | Không lặp state transition |
| Button value bị thay đổi hoặc tham chiếu resource khác | Tải resource server-side và kiểm tra lại quyền |
| Hai callback cùng action đến đồng thời | Unique idempotency key chỉ tạo một command |
| Request hợp lệ được replay trong cửa sổ timestamp | Dedup/state guard ngăn side effect lặp |
| Bot có chat:write nhưng actor không có quyền nghiệp vụ | Không gửi message/action nhạy cảm |
| Actor được phép nhưng bot thiếu scope hoặc không ở channel | Business allow nhưng outbound delivery báo lỗi capability/destination |
| OAuth callback có state sai hoặc đã dùng | Từ chối callback |
| Audit log ghi decision | Không chứa Signing Secret, token hoặc webhook URL |

Dùng fake clock để test cửa sổ timestamp. Dùng secret test riêng và raw body cố định để kiểm tra HMAC. Dùng database thật hoặc Testcontainers cho unique constraint và race condition. Không dùng Signing Secret production trong unit test.

## 19. Checklist trước khi triển khai

- [ ] Xác minh Slack signature trên raw body trước khi parse hoặc xử lý.
- [ ] Kiểm tra X-Slack-Request-Timestamp và giới hạn clock skew.
- [ ] Dùng HMAC-SHA256 và constant-time comparison.
- [ ] Đồng bộ clock server và bảo vệ Signing Secret.
- [ ] Hiểu signature hợp lệ chỉ xác thực request, không cấp business permission.
- [ ] Resolve api_app_id, team_id và enterprise_id với installation đã lưu.
- [ ] Chỉ lấy token từ installation tương ứng, không từ payload.
- [ ] Phân biệt Signing Secret, Bot/User Token, App-level Token và Webhook URL.
- [ ] Kiểm tra OAuth scope như capability của app.
- [ ] Resolve actor bằng Slack user ID và directory nội bộ.
- [ ] Kiểm tra tenant, role, resource, action và trạng thái domain.
- [ ] Không tin value, slash command text, channel ID hoặc metadata như bằng chứng quyền.
- [ ] Dùng idempotency key và state transition guard để chống replay.
- [ ] Revalidate điều kiện quan trọng khi worker thực thi action trễ.
- [ ] Bảo vệ OAuth state và ràng buộc installation với tenant.
- [ ] Ghi audit allow/deny nhưng không lộ secret hoặc payload nhạy cảm.
- [ ] Kiểm thử riêng signature, installation, scope, actor và business authorization.

Chữ ký hợp lệ trả lời “request có đến từ Slack và còn nguyên vẹn không?”. Authorization trả lời “actor này có được phép thực hiện hành động này trên resource này trong tenant này không?”. Giữ hai câu hỏi tách biệt, xác định installation và actor từ dữ liệu đã xác thực, rồi kiểm tra quyền server-side sẽ ngăn Slack app trở thành một đường vòng để vượt qua policy nghiệp vụ.

## Tài liệu Slack tham khảo

- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [OAuth scopes](https://docs.slack.dev/reference/scopes/)
- [Installing with OAuth](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Interactivity](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Slack API authentication](https://docs.slack.dev/authentication/)
