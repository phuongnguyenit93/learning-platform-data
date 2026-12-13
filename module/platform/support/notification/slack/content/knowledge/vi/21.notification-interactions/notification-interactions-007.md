# Xác minh quyền người thao tác trước khi thay đổi dữ liệu nghiệp vụ

Một nút Block Kit như **Đóng ticket**, **Phê duyệt hoàn tiền** hoặc **Chuyển sự cố sang trạng thái Resolved** có thể khởi chạy một thay đổi quan trọng trong hệ thống. Việc người dùng nhìn thấy và bấm được nút không chứng minh họ có quyền thực hiện thao tác đó. Ứng dụng phải xác minh request thực sự đến từ Slack, xác định đúng người và workspace, rồi kiểm tra quyền trên bản ghi nghiệp vụ hiện tại trước khi cập nhật database.

Bài học này thuộc chương **Tương tác thông báo** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là bảo vệ các thao tác được kích hoạt từ Slack, phân biệt xác thực nguồn request với phân quyền actor, kiểm tra quyền trên từng tài nguyên và ngăn thao tác sai workspace, sai trạng thái hoặc bị phát lại.

Sau bài học, bạn có thể:

- Xác minh chữ ký Slack bằng Signing Secret trước khi phân tích interaction payload.
- Phân biệt tính xác thực/toàn vẹn của request với quyền nghiệp vụ của người thao tác.
- Ánh xạ `api_app_id`, workspace hoặc enterprise và `user.id` sang installation, tenant và tài khoản nội bộ.
- Kiểm tra `action_id`, `value`, `private_metadata`, channel và resource ID như dữ liệu đầu vào cần xác minh.
- Thực hiện authorization ở cấp đối tượng và kiểm tra state transition trong transaction.
- Ngăn double click, replay và race condition bằng idempotency cùng optimistic locking.
- Acknowledge interaction trong giới hạn thời gian của Slack mà vẫn bảo đảm lệnh được lưu bền vững.
- Tích hợp quy trình an toàn vào Spring Boot và kiểm thử các trường hợp bị từ chối.

## 1. Một lần bấm nút không phải là quyền được thay đổi dữ liệu

Giả sử bot gửi vào `#support` một message có nút **Đóng ticket**. Một nhân viên nhìn thấy message và bấm nút. Slack gửi interaction payload tới Request URL của ứng dụng. Payload cho biết người bấm, workspace, vị trí của nút và action được kích hoạt.

Ứng dụng không được lập tức lấy `ticket_id` từ `value` rồi cập nhật `status='CLOSED'`. Cần xác minh lần lượt:

1. Request được ký bằng Signing Secret của đúng Slack app và chưa quá cũ.
2. `api_app_id` thuộc app mà endpoint đang xử lý.
3. Workspace hoặc enterprise trong payload khớp với installation đã lưu.
4. `user.id` ánh xạ tới một actor hợp lệ trong tenant đó.
5. `action_id` là thao tác mà ứng dụng cho phép.
6. Ticket tồn tại trong đúng tenant và vẫn ở trạng thái cho phép đóng.
7. Actor có quyền đóng ticket đó theo role, assignment hoặc policy nghiệp vụ.
8. Bản ghi được cập nhật nguyên tử, không bị một thao tác khác thay đổi trong lúc kiểm tra.

Chỉ khi tất cả điều kiện cần thiết đều đúng, ứng dụng mới thực hiện mutation. Nếu bất kỳ bước nào thất bại, không thay đổi dữ liệu nghiệp vụ.

## 2. Phân biệt xác thực request và phân quyền actor

Có hai câu hỏi khác nhau:

| Kiểm tra | Câu hỏi | Cơ chế |
|---|---|---|
| Xác thực request (authentication of origin) | Request có thực sự được Slack gửi và nội dung có bị sửa trên đường truyền không? | `X-Slack-Signature`, `X-Slack-Request-Timestamp` và Signing Secret |
| Phân quyền nghiệp vụ (authorization) | Người dùng nào đang thao tác, họ có quyền với bản ghi và hành động này không? | `user.id`, workspace/enterprise, tài khoản nội bộ, role, assignment, policy và trạng thái dữ liệu |

Chữ ký hợp lệ chỉ chứng minh request khớp với chữ ký Slack tạo ra. Nó không chứng minh người bấm là quản trị viên, chủ ticket hoặc người trực. Một nhân viên bình thường cũng có thể tạo ra một interaction hợp lệ bằng cách bấm nút mà họ được phép nhìn thấy.

Tương tự, kiểm tra user ID có trong workspace không đồng nghĩa người đó được phép thay đổi mọi ticket trong workspace. Phải kiểm tra quyền ở cấp đối tượng (object-level authorization) cho từng tài nguyên và từng hành động.

Không dùng verification token cũ thay cho Signing Secret. Slack khuyến nghị xác minh request bằng HMAC signature; trường `token` trong một số payload là cơ chế verification token đã deprecated.

## 3. Quy trình xử lý interaction an toàn

Một request từ Block Kit đi qua các lớp sau:

```text
Slack interaction POST
          |
          v
Read raw request body + headers
          |
          v
Verify timestamp and HMAC signature
          |
          v
Parse form field `payload` as JSON
          |
          v
Validate app + installation context
          |
          v
Resolve actor from workspace + user ID
          |
          v
Allowlist action and parse target reference
          |
          v
Load resource in the same tenant
          |
          v
Authorize actor + check current state
          |
          v
Commit business mutation atomically
          |
          v
ACK Slack / show result
```

Các bước xác minh chữ ký phải xảy ra trước khi parse hoặc tin vào payload. Các bước phân quyền phải xảy ra trước khi mutation. Với thao tác dài, có thể lưu command bền vững rồi acknowledge; worker sẽ xác minh lại quyền và trạng thái ngay trước khi cập nhật.

## 4. Xác minh Slack Signing Secret trên raw request body

Slack gửi `X-Slack-Signature` và `X-Slack-Request-Timestamp` trong HTTP headers. Chữ ký được tạo từ chuỗi:

```text
v0:{timestamp}:{raw_request_body}
```

Sau đó Slack tính HMAC-SHA256 bằng Signing Secret của app và đặt tiền tố `v0=` trước chuỗi hex digest. Ứng dụng phải tính lại chữ ký từ đúng raw body nhận được và so sánh với header. Không deserialize JSON, decode form, đổi thứ tự tham số, chuẩn hóa khoảng trắng hoặc chuyển newline trước khi tính chữ ký.

Slack khuyến nghị từ chối request có timestamp lệch quá năm phút so với đồng hồ server để giảm nguy cơ replay. So sánh chữ ký bằng hàm constant-time như `MessageDigest.isEqual`, không dùng phép so sánh chuỗi thông thường có thể dừng sớm theo byte khác nhau.

Ví dụ verifier Java 17:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SlackRequestVerifier {
    private static final long MAX_CLOCK_SKEW_SECONDS = 5 * 60;
    private final byte[] signingSecret;
    private final Clock clock;

    public SlackRequestVerifier(String signingSecret, Clock clock) {
        if (signingSecret == null || signingSecret.isBlank()) {
            throw new IllegalArgumentException("Slack signing secret is required");
        }
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public boolean isValid(
            byte[] rawBody,
            String timestampHeader,
            String signatureHeader) {

        if (rawBody == null || timestampHeader == null || signatureHeader == null) {
            return false;
        }

        final long requestTimestamp;
        try {
            requestTimestamp = Long.parseLong(timestampHeader);
        } catch (NumberFormatException invalidTimestamp) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (requestTimestamp < now - MAX_CLOCK_SKEW_SECONDS
                || requestTimestamp > now + MAX_CLOCK_SKEW_SECONDS) {
            return false;
        }

        try {
            byte[] prefix = ("v0:" + timestampHeader + ":")
                    .getBytes(StandardCharsets.US_ASCII);
            byte[] baseString = new byte[prefix.length + rawBody.length];
            System.arraycopy(prefix, 0, baseString, 0, prefix.length);
            System.arraycopy(rawBody, 0, baseString, prefix.length, rawBody.length);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(baseString);

            String expected = "v0=" + HexFormat.of().formatHex(digest);
            byte[] expectedBytes = expected.getBytes(StandardCharsets.US_ASCII);
            byte[] receivedBytes = signatureHeader.getBytes(StandardCharsets.US_ASCII);
            if (receivedBytes.length != expectedBytes.length) {
                return false;
            }
            return MessageDigest.isEqual(expectedBytes, receivedBytes);
        } catch (Exception cryptoFailure) {
            throw new IllegalStateException(
                    "Could not verify Slack request signature", cryptoFailure);
        }
    }
}
```

Signing Secret phải được nạp từ secret manager hoặc biến môi trường, không commit vào source code. `Clock` được inject để kiểm thử timestamp mà không phụ thuộc đồng hồ thật. Đoạn code giả định request body UTF-8 theo Slack; cần giới hạn kích thước body trước khi đọc toàn bộ để tránh request quá lớn tiêu thụ bộ nhớ.

`MessageDigest.isEqual` là cách so sánh byte constant-time phù hợp cho digest. Không ghi raw body hoặc signature vào log production vì payload có thể chứa `response_url`, `trigger_id` và dữ liệu người dùng.

## 5. Đọc payload sau khi xác minh chữ ký

Interaction Request URL nhận HTTP POST dạng `application/x-www-form-urlencoded`. Body chứa trường `payload`, giá trị của trường này là JSON. Vì vậy, thứ tự đúng là:

1. Đọc nguyên body bytes.
2. Xác minh signature trên chính bytes đó.
3. Decode form body.
4. Lấy giá trị `payload` và parse JSON.
5. Kiểm tra loại payload như `block_actions`, `view_submission` hoặc `view_closed`.

Không dùng `@RequestBody SomeDto` để deserialize trực tiếp trước khi verifier có raw body. Nếu framework đã tiêu thụ body và serialize lại DTO, chuỗi được ký có thể không còn giống chuỗi ban đầu.

Ví dụ helper lấy form parameter sau bước xác minh:

```java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

public final class SlackFormParser {
    private SlackFormParser() {}

    public static Map<String, String> parse(String rawBody) {
        Map<String, String> values = new HashMap<>();
        for (String pair : rawBody.split("&")) {
            int separator = pair.indexOf('=');
            String rawKey = separator < 0 ? pair : pair.substring(0, separator);
            String rawValue = separator < 0 ? "" : pair.substring(separator + 1);
            String key = URLDecoder.decode(rawKey, StandardCharsets.UTF_8);
            String value = URLDecoder.decode(rawValue, StandardCharsets.UTF_8);
            if (values.putIfAbsent(key, value) != null) {
                throw new IllegalArgumentException("Duplicate form field: " + key);
            }
        }
        return values;
    }
}
```

Đối với interactivity payload, lấy `form.get("payload")` rồi parse JSON bằng Jackson. Nếu ứng dụng nhận slash command ở endpoint khác, payload của slash command là các form fields riêng như `team_id`, `user_id` và `command`, không phải cấu trúc JSON `payload` giống Block Kit. Mỗi endpoint cần parser tương ứng nhưng đều phải xác minh chữ ký trên raw body trước.

## 6. Kiểm tra app, workspace và enterprise installation

Sau khi chữ ký hợp lệ, xác minh request thuộc đúng app và đúng installation:

- `api_app_id` phải khớp app ID cấu hình cho endpoint.
- `team.id` xác định workspace nơi người dùng tương tác nếu payload có trường này.
- `enterprise.id` cung cấp ngữ cảnh Enterprise Grid khi có.
- `user.id` là Slack user đã thực hiện tương tác.
- `channel.id`, `container` hoặc `view` cung cấp vị trí tương tác tùy loại payload.

Trong một số org-installed context, `team` có thể là `null`. Khi đó, không tự chọn workspace từ một giá trị mặc định. Hãy resolve installation bằng `enterprise.id` cùng context tài nguyên đã được lưu ở phía server. Nếu không xác định duy nhất tenant/workspace, từ chối thao tác và yêu cầu một context rõ ràng.

Ví dụ ánh xạ context:

```java
public record SlackInstallationContext(
        String apiAppId,
        String workspaceId,
        String enterpriseId,
        String botTokenReference) {
}

public record SlackActor(
        String workspaceId,
        String slackUserId,
        String internalUserId) {
}
```

`botTokenReference` chỉ là khóa tra cứu secret, không phải token để trả về payload hoặc log. Token được lấy từ kho cài đặt theo workspace sau khi context đã được xác minh.

Không dùng `team_domain`, `team_name`, `user_name` hoặc email hiển thị làm định danh bảo mật. Các giá trị này có thể đổi hoặc không duy nhất. Dùng Slack IDs kết hợp với installation đã lưu. Nếu có Slack Connect, người thao tác có thể đến từ tổ chức khác; phải kiểm tra actor đó có tài khoản/role được phép trong tenant nghiệp vụ thay vì suy ra quyền chỉ từ việc họ nhìn thấy shared channel.

## 7. Xác định actor và kiểm tra quyền trong hệ thống nghiệp vụ

Sau khi xác định workspace, ánh xạ cặp `(workspace_id, slack_user_id)` sang tài khoản nội bộ. Tài khoản có thể bị vô hiệu hóa, rời nhóm hoặc mất role sau khi message được gửi. Vì vậy, không nên lưu quyền tại thời điểm render button rồi dùng lại khi người dùng bấm.

Authorization phải kiểm tra cả hành động và đối tượng. Ví dụ:

| Hành động | Điều kiện actor | Điều kiện tài nguyên |
|---|---|---|
| `ticket.close` | Có quyền xử lý ticket hoặc là assignee hợp lệ | Ticket thuộc workspace, chưa đóng và cho phép chuyển sang Closed |
| `ticket.reassign` | Có role điều phối hoặc supervisor | Người nhận mới thuộc queue/workspace hợp lệ |
| `refund.approve` | Có quyền phê duyệt và nằm trong hạn mức | Refund thuộc tenant và còn ở trạng thái Pending |
| `incident.resolve` | Là on-call hiện tại hoặc incident commander | Incident đúng workspace, chưa được resolve bởi người khác |
| `deployment.rollback` | Có quyền release/operations theo policy | Deployment thuộc service được actor phụ trách và version còn hiện hành |

Một nút chỉ nên xuất hiện với người dự kiến có quyền để cải thiện UX. Tuy nhiên, ẩn nút không thay thế kiểm tra ở server. Message có thể tồn tại lâu sau khi role thay đổi; người dùng có thể nhấn một nút cũ hoặc gửi lại payload đã lưu.

Khi actor không có quyền, không tiết lộ dữ liệu nhạy cảm của tài nguyên. Nếu ticket không thuộc workspace của actor, có thể trả thông báo chung như “Bạn không thể thực hiện thao tác này” thay vì xác nhận ticket có tồn tại ở tenant khác.

## 8. Không tin action_id, value hoặc private_metadata như quyền

`action_id` xác định thành phần tương tác mà ứng dụng đã tạo. Hãy dùng allowlist để ánh xạ action ID sang handler đã biết:

```java
switch (action.actionId()) {
    case "ticket_close" -> ticketActionHandler.close(...);
    case "ticket_reassign" -> ticketActionHandler.reassign(...);
    case "incident_acknowledge" -> incidentActionHandler.acknowledge(...);
    default -> throw new UnsupportedInteractionException();
}
```

Không dùng reflection để gọi method theo chuỗi `action_id` tùy ý. Không ghép `action_id` trực tiếp vào tên SQL, class hoặc URL.

`value` là dữ liệu do ứng dụng đặt trong interactive component và được gửi lại trong payload. Giá trị này có thể chứa một resource reference hoặc option người dùng chọn, nhưng không phải bằng chứng về quyền. Ví dụ, `value="ticket:SUP-2041"` chỉ giúp server tìm ticket; server vẫn phải tải ticket từ database và kiểm tra tenant, owner, role cùng trạng thái.

Tránh đặt các dữ liệu có quyền quyết định vào `value`, ví dụ:

- `is_admin=true`.
- `approved_by=U123`.
- `amount=500000000` mà không tải lại giá trị hoàn tiền từ database.
- `workspace_id` hoặc `channel_id` do client có thể gửi lại mà không kiểm tra.
- `skip_authorization=true` hoặc một cờ bỏ qua policy.

`private_metadata` trong modal cũng không phải vùng bí mật hoặc bằng chứng phân quyền. Nó có thể mang một opaque server-side reference; khi nhận lại, tra reference đó trong database, kiểm tra actor, workspace, thời hạn và trạng thái. Không nhúng token, quyền admin hoặc dữ liệu nhạy cảm vào metadata.

`view.hash` giúp kiểm soát việc cập nhật một view đúng phiên bản trong Slack, không thay thế optimistic locking trên bản ghi nghiệp vụ. `trigger_id` chỉ là mã ngắn hạn để gọi modal; nó không chứng minh actor được phép phê duyệt một giao dịch.

## 9. Xác minh ngữ cảnh message và resource

Nếu button nằm trên một message trong channel, payload có thể chứa `channel`, `message`, `container` và `user`. Không chỉ dựa vào channel ID để xác định resource. Message có thể đã được cập nhật, chuyển ngữ cảnh hoặc được tạo bởi một phiên bản app cũ.

Một cách an toàn là lưu mapping phía server khi tạo message:

```text
slack_message_reference
  workspace_id
  channel_id
  message_ts
  resource_type
  resource_id
  allowed_action_set
  created_by_app_id
  expires_at
```

Khi nhận action, dùng `(workspace_id, channel_id, message_ts)` hoặc reference opaque để tìm mapping. Sau đó kiểm tra:

- Mapping thuộc đúng app installation.
- Resource vẫn tồn tại trong cùng workspace/tenant.
- `action_id` thuộc `allowed_action_set` của message.
- Message reference chưa hết hạn hoặc bị thu hồi.
- Actor hiện tại có quyền với resource tại thời điểm thao tác.

Nếu payload đến từ modal, `view.id`, `callback_id` và `private_metadata` giúp xác định view/luồng. Vẫn phải kiểm tra user và workspace theo installation. `state.values` chứa dữ liệu nhập từ các input block; validate kiểu, phạm vi và các ràng buộc nghiệp vụ như với bất kỳ form nào khác.

## 10. Kiểm tra state transition trong cùng transaction

Ngay cả khi actor có quyền, trạng thái tài nguyên có thể đã thay đổi kể từ lúc bot đăng message. Ví dụ, hai người cùng nhấn **Approve** cho một refund. Nếu cả hai request chỉ đọc trạng thái `PENDING`, rồi cập nhật riêng rẽ, hệ thống có thể thực hiện cùng một hành động hai lần.

Kiểm tra state transition và ghi mutation trong cùng transaction database. Dùng optimistic locking hoặc câu lệnh update có điều kiện:

```sql
UPDATE support_ticket
SET status = 'CLOSED',
    closed_by = :actor_id,
    closed_at = now(),
    version = version + 1
WHERE id = :ticket_id
  AND workspace_id = :workspace_id
  AND status IN ('OPEN', 'WAITING_FOR_CUSTOMER')
  AND version = :expected_version;
```

Nếu số hàng được cập nhật là 0, trạng thái đã đổi, version cũ hoặc ticket không thuộc tenant. Không chạy một câu UPDATE thứ hai bỏ qua các điều kiện chỉ để “cố hoàn tất”. Hãy tải lại và trả kết quả xung đột phù hợp.

Với JPA, có thể dùng `@Version`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class SupportTicket {
    @Id
    private String id;

    private String workspaceId;
    private String assigneeUserId;
    private String status;
    private String closedBy;

    @Version
    private long version;

    public void close(String actorId) {
        if (!"OPEN".equals(status)
                && !"WAITING_FOR_CUSTOMER".equals(status)) {
            throw new IllegalStateException("Ticket cannot be closed from current state");
        }
        this.status = "CLOSED";
        this.closedBy = actorId;
    }
}
```

Repository phải tải entity theo cả resource ID và workspace ID. Khi transaction commit, JPA kiểm tra version; nếu một request khác đã cập nhật trước, transaction hiện tại nhận optimistic locking exception và không ghi đè thay đổi mới.

Một policy có thể kiểm tra quyền theo vai trò và quan hệ với ticket:

```java
import org.springframework.stereotype.Component;
import org.springframework.security.access.AccessDeniedException;

@Component
public class TicketAuthorization {
    private final RoleRepository roles;

    public TicketAuthorization(RoleRepository roles) {
        this.roles = roles;
    }

    public void requireCanClose(SlackActor actor, SupportTicket ticket) {
        if (!actor.workspaceId().equals(ticket.getWorkspaceId())) {
            throw new ResourceNotFoundException();
        }

        boolean supervisor = roles.hasPermission(
                actor.workspaceId(), actor.internalUserId(), "ticket.close.any");
        boolean assignee = actor.internalUserId().equals(ticket.getAssigneeUserId());

        if (!supervisor && !assignee) {
            throw new AccessDeniedException("Not allowed to close this ticket");
        }
    }
}
```

`RoleRepository.hasPermission` phải đọc quyền từ nguồn dữ liệu nội bộ có thẩm quyền và cùng tenant. Nếu nghiệp vụ yêu cầu assignee chỉ được đóng ticket ở một số queue hoặc trạng thái, bổ sung các điều kiện đó trong policy; không suy quyền từ việc actor nhìn thấy channel chứa message.

## 11. Thực hiện authorization trong service layer

Controller chỉ xác minh chữ ký, parse payload và tạo actor context. Business service là nơi kiểm tra quyền và cập nhật dữ liệu. Nhờ vậy, thao tác từ Slack, REST API hoặc UI khác có thể dùng chung policy.

Ví dụ service đóng ticket:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TicketActionService {
    private final TicketRepository tickets;
    private final TicketAuthorization authorization;

    public TicketActionService(
            TicketRepository tickets,
            TicketAuthorization authorization) {
        this.tickets = tickets;
        this.authorization = authorization;
    }

    @Transactional
    public void closeTicket(
            SlackActor actor,
            String ticketId,
            long expectedVersion) {

        SupportTicket ticket = tickets
                .findByIdAndWorkspaceId(ticketId, actor.workspaceId())
                .orElseThrow(ResourceNotFoundException::new);

        authorization.requireCanClose(actor, ticket);

        if (ticket.getVersion() != expectedVersion) {
            throw new StaleInteractionException();
        }

        ticket.close(actor.internalUserId());
    }
}
```

`TicketAuthorization.requireCanClose` nên đọc role/assignment từ nguồn dữ liệu có thẩm quyền và ném lỗi nếu actor không hợp lệ. Không lấy role từ `value`, `private_metadata`, tên hiển thị hoặc text của button. `expectedVersion` giúp phát hiện message cũ; state transition trong entity vẫn phải kiểm tra trạng thái hiện tại.

Không gọi Slack Web API, hệ thống thanh toán hoặc dịch vụ bên ngoài khi transaction database đang giữ lock. Nếu thao tác cần side effect bên ngoài, commit một command/outbox record trong cùng transaction, rồi worker thực hiện side effect theo cơ chế có idempotency và đối soát.

## 12. Idempotency và chống thao tác bị phát lại

Chữ ký Slack có timestamp và cửa sổ thời gian nhằm giảm replay, nhưng nó không thay thế idempotency. Một request hợp lệ có thể được gửi lại trong khoảng thời gian cho phép; người dùng cũng có thể double click hoặc bấm lại một message cũ.

Nên kết hợp nhiều lớp:

1. Tạo fingerprint từ raw body hoặc một request identifier của interaction để nhận biết cùng một payload được gửi lại.
2. Lưu request fingerprint với unique constraint theo app/workspace để không xử lý cùng một payload hai lần.
3. Với block action, có thể dùng `action_ts` kết hợp `api_app_id`, workspace, user và action ID làm dấu nhận diện lần bấm.
4. Tạo idempotency key cho business command dựa trên resource, hành động và phiên bản/trạng thái nguồn.
5. Dùng update có điều kiện hoặc optimistic locking để lần bấm thứ hai không thực hiện lại state transition đã hoàn tất.

Ví dụ bảng inbox:

```sql
CREATE TABLE slack_interaction_inbox (
    id                  UUID PRIMARY KEY,
    app_id              VARCHAR(32) NOT NULL,
    installation_key    VARCHAR(120) NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    action_key          VARCHAR(160),
    received_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    status              VARCHAR(16) NOT NULL DEFAULT 'RECEIVED',
    CONSTRAINT uq_slack_interaction_request
        UNIQUE (app_id, installation_key, request_fingerprint)
);
```

Fingerprint có thể là SHA-256 của raw body; nó chỉ dùng để nhận biết request giống hệt nhau, không phải chữ ký xác thực. Nếu cùng payload được nhận lại, trả acknowledgment phù hợp nhưng không chạy mutation lần hai. `action_ts` có thể hỗ trợ nhận diện lần bấm trong payload `block_actions`; với các loại payload khác, chọn identifier phù hợp và luôn có business idempotency ở tầng database.

Không dùng timestamp header làm idempotency key duy nhất: nhiều interaction khác nhau có thể xảy ra trong cùng giây, và cùng request có thể được phát lại với cùng timestamp. Cũng không dựa duy nhất vào việc button bị disable sau click; client có thể chưa kịp cập nhật hoặc người dùng có thể bấm ở một message khác.

## 13. Acknowledge trong 3 giây và xử lý bất đồng bộ

Slack yêu cầu app phản hồi HTTP 200 để acknowledge một interaction hợp lệ trong vòng 3 giây. `trigger_id` dùng để mở modal cũng hết hạn sau 3 giây và chỉ được sử dụng một lần. Vì vậy, handler không nên chờ một workflow dài, truy vấn nhiều dịch vụ hoặc gọi API ngoài có thể kéo dài.

Có hai cách xử lý:

| Cách | Khi phù hợp | Luồng |
|---|---|---|
| Xử lý đồng bộ ngắn | Mutation database nhanh và có thể hoàn tất trong thời hạn ACK | Verify → authorize → transaction mutation → trả HTTP 200 |
| Lưu command rồi xử lý nền | Cần nhiều bước, gọi dịch vụ ngoài hoặc có thể mất hơn 3 giây | Verify → validate context → persist inbox command → ACK 200 → worker authorize lại → mutation |

Trong chế độ bất đồng bộ, chỉ acknowledge sau khi command đã được lưu bền vững. Không trả HTTP 200 rồi mới cố gắng đưa command vào queue; nếu enqueue thất bại, thao tác người dùng đã được ACK nhưng hệ thống không có công việc để thực hiện.

Worker phải kiểm tra quyền lại ngay trước mutation. Giữa lúc request được nhận và lúc worker xử lý, user có thể bị thu hồi role, ticket có thể được người khác đóng hoặc workspace installation có thể bị vô hiệu hóa. Context đã xác thực lúc nhận request không đóng băng quyền nghiệp vụ trong tương lai.

Nếu actor không được phép, request vẫn là interaction hợp lệ từ Slack. Hãy ACK đúng hạn và hiển thị thông báo từ chối phù hợp, ví dụ response body/ephemeral response tùy loại interaction. Không trả lỗi timeout chỉ vì người dùng thiếu quyền; đó là một kết quả nghiệp vụ cần giải thích rõ.

## 14. Xử lý response_url và trigger_id như capability nhạy cảm

Một số interaction payload có `response_url`, có thể dùng để gửi message phản hồi về nơi tương tác. Slack cho phép dùng URL này tối đa năm lần trong vòng 30 phút; đường phản hồi này có thể bypass quyền đăng message thông thường của channel vì nó được gắn với interaction ban đầu.

Do đó, `response_url` là một bearer capability: ai có URL có thể sử dụng quyền phản hồi mà URL đại diện trong giới hạn của nó. Không log URL, không đưa vào analytics, không trả nó cho frontend khác và không lưu lâu hơn cần thiết. Nếu cần dùng bất đồng bộ, mã hóa khi lưu và đặt TTL ngắn; hoặc dùng Slack Web API với token đã lưu theo installation để gửi kết quả.

`trigger_id` cũng là giá trị ngắn hạn, dùng một lần để mở modal. Nó không phải user identity và không chứng minh quyền nghiệp vụ. Không lưu hoặc tái sử dụng trigger ID như một session token.

## 15. Mẫu controller Spring Boot

Ví dụ controller dưới đây thể hiện thứ tự: đọc raw body, xác minh chữ ký, parse form, parse interaction payload, xác minh app ID, rồi chuyển sang service. Các DTO và `InteractionCommandService` là kiểu thuộc ứng dụng minh họa.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SlackInteractionController {
    private final SlackRequestVerifier verifier;
    private final ObjectMapper objectMapper;
    private final InteractionCommandFactory commandFactory;
    private final InteractionCommandService commands;
    private final String expectedAppId;

    public SlackInteractionController(
            SlackRequestVerifier verifier,
            ObjectMapper objectMapper,
            InteractionCommandFactory commandFactory,
            InteractionCommandService commands,
            SlackAppProperties properties) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.commandFactory = commandFactory;
        this.commands = commands;
        this.expectedAppId = properties.appId();
    }

    @PostMapping(
            path = "/slack/interactions",
            consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    public ResponseEntity<Void> receive(HttpServletRequest request)
            throws IOException {

        byte[] rawBody = request.getInputStream().readNBytes(256 * 1024 + 1);
        if (rawBody.length > 256 * 1024) {
            return ResponseEntity.status(413).build();
        }

        String timestamp = request.getHeader("X-Slack-Request-Timestamp");
        String signature = request.getHeader("X-Slack-Signature");
        if (!verifier.isValid(rawBody, timestamp, signature)) {
            return ResponseEntity.status(401).build();
        }

        String rawText = new String(rawBody, StandardCharsets.UTF_8);
        Map<String, String> form = SlackFormParser.parse(rawText);
        String payloadJson = form.get("payload");
        if (payloadJson == null || payloadJson.isBlank()) {
            return ResponseEntity.badRequest().build();
        }

        SlackInteractionPayload payload = objectMapper.readValue(
                payloadJson, SlackInteractionPayload.class);

        if (!expectedAppId.equals(payload.apiAppId())) {
            return ResponseEntity.status(403).build();
        }

        // Map to an allowlisted command; do not persist the full Slack payload.
        // The worker performs final authorization and state checks before mutation.
        CapturedInteraction command = commandFactory.fromVerifiedPayload(payload);
        commands.acceptVerifiedPayload(command, fingerprint(rawBody));

        return ResponseEntity.ok().build();
    }

    private String fingerprint(byte[] rawBody) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(rawBody);
            return java.util.HexFormat.of().formatHex(digest);
        } catch (java.security.NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is unavailable", impossible);
        }
    }
}
```

Đây là khung triển khai cho luồng bất đồng bộ: `acceptVerifiedPayload` phải ghi inbox command bền vững trong transaction trước khi controller trả HTTP 200. Worker không được coi payload đã verify là lệnh đã được authorize; nó vẫn phải resolve installation, actor, resource và policy trước khi thay đổi dữ liệu.

Trong production, cần giới hạn body ở tầng reverse proxy và servlet container, xác minh Content-Type, xử lý lỗi parse và trả response an toàn. `readNBytes` trong ví dụ cũng giới hạn số byte ứng dụng đọc vào bộ nhớ. `acceptVerifiedPayload` phải resolve một installation key ổn định, chỉ lưu các field allowlist cần cho command và fingerprint; không lưu raw body, `response_url` hoặc `trigger_id` theo mặc định. Nếu request hợp lệ nhưng actor không có quyền, worker lưu kết quả `DENIED` và gửi phản hồi phù hợp. Nếu fingerprint đã tồn tại, không enqueue mutation lần hai.

`InteractionCommandFactory` chỉ trích xuất các field cần thiết như app ID, workspace/enterprise reference, user ID, action ID, resource reference, expected version và action timestamp. Nó không sao chép `response_url`, `trigger_id`, token hoặc toàn bộ JSON payload vào inbox.

## 16. Mẫu kiểm tra quyền và mutation

Ví dụ worker xử lý command:

```java
public void handle(CapturedInteraction interaction) {
    SlackInstallationContext installation = installations.resolve(
            interaction.apiAppId(),
            interaction.teamId(),
            interaction.enterpriseId(),
            interaction.resourceContext());

    SlackActor actor = actors.resolve(
            installation.workspaceId(), interaction.userId());

    switch (interaction.actionId()) {
        case "ticket_close" -> ticketActions.closeTicket(
                actor,
                interaction.ticketReference(),
                interaction.expectedVersion());
        case "refund_approve" -> refundActions.approve(
                actor,
                interaction.refundReference(),
                interaction.expectedVersion());
        default -> throw new UnsupportedInteractionException();
    }
}
```

`CapturedInteraction` chỉ chứa các giá trị đã được parse và giới hạn độ dài; các reference vẫn phải được tra cứu trong database. `installation.resolve` không được dùng workspace do client tự gửi nếu nó không khớp installation đã lưu. Mỗi business service thực hiện authorization riêng và mutation trong transaction. Không có một hàm `isAdmin` chung đủ để thay thế quyền theo từng loại tài nguyên.

## 17. Các lỗi bảo mật thường gặp

**Chỉ kiểm tra chữ ký rồi cập nhật dữ liệu.** Chữ ký xác thực nguồn request, không cấp quyền cho actor. Phải kiểm tra role và quyền trên resource.

**Tin `value` của button.** `value` là input giúp xác định target hoặc lựa chọn; luôn tải lại resource và kiểm tra tenant, trạng thái cùng quyền.

**Dùng username hoặc email làm identity.** Dùng `team.id`/`enterprise.id` và `user.id`, rồi ánh xạ sang tài khoản nội bộ đã xác minh.

**Tin rằng nút ẩn đồng nghĩa không thể gọi action.** Message cũ vẫn có thể được tương tác; server phải kiểm tra quyền tại thời điểm thao tác.

**Chỉ kiểm tra role ở cấp workspace.** Người dùng có thể có role chung nhưng không có quyền với một ticket, refund hoặc incident cụ thể. Cần object-level authorization.

**Không kiểm tra tenant.** Luôn tải resource theo cả ID và workspace/tenant; không cho phép ID từ workspace khác truy cập qua một button.

**Không kiểm tra trạng thái hiện tại.** Một ticket đã đóng hoặc refund đã duyệt không được thực hiện lại chỉ vì button cũ còn tồn tại.

**Không chống double click hoặc replay.** Dùng request fingerprint, business idempotency key, unique constraint và optimistic locking.

**Parse body trước khi verify.** Việc decode/serialize lại có thể làm thay đổi raw body và phá vỡ phép xác minh. Verify trước, parse sau.

**Log toàn bộ payload.** Payload có thể chứa `response_url`, `trigger_id` và dữ liệu người dùng. Chỉ log IDs đã làm sạch, action ID và kết quả policy.

**ACK trước khi lưu command.** Nếu lưu queue thất bại sau khi đã trả 200, thao tác có thể mất. Persist bền vững trước khi ACK trong luồng async.

## 18. Kiểm thử authorization và interaction

Unit test nên tập trung vào verifier, context resolver, authorization policy và business service. Integration test nên dùng database để xác minh transaction, unique constraint và optimistic locking.

| Tình huống | Kết quả mong đợi |
|---|---|
| Signature hợp lệ, timestamp mới | Payload được tiếp tục xử lý |
| Signature sai hoặc body bị sửa | HTTP 401, không parse hoặc enqueue command |
| Timestamp lệch quá 5 phút | Từ chối request |
| Thiếu header signature/timestamp | Từ chối request |
| `api_app_id` không đúng | Không xử lý command |
| `team.id` không thuộc installation | Từ chối context |
| Org-installed payload không có `team` và không resolve được enterprise context | Fail closed, không mutation |
| User không ánh xạ được trong tenant | Từ chối actor |
| User đã bị vô hiệu hóa hoặc mất role | Từ chối thao tác |
| Actor hợp lệ nhưng không có quyền trên ticket | Không cập nhật ticket |
| Ticket thuộc workspace khác | Không tiết lộ hoặc thay đổi resource |
| `action_id` không nằm trong allowlist | Từ chối action |
| `value` chứa ticket ID giả hoặc không hợp lệ | Không tìm thấy resource hợp lệ; không mutation |
| `private_metadata` bị stale | Reference hết hạn hoặc không khớp actor thì từ chối |
| Hai request cùng fingerprint | Chỉ một command được xử lý |
| Hai actor cùng approve một refund | Chỉ một state transition thành công |
| Version đã thay đổi | Trả conflict/stale action, không ghi đè |
| Command được lưu rồi worker chạy sau khi role bị thu hồi | Worker re-authorize và từ chối |
| Queue/database lỗi trước ACK | Không trả 200 thành công |
| Handler xử lý dài | Persist command rồi ACK trong 3 giây; worker xử lý tiếp |
| Log kiểm tra | Không có signing secret, token, response URL hoặc raw payload |

Verifier test nên tạo HMAC từ một body cố định, sau đó thay một byte để xác minh signature không còn hợp lệ. Test timestamp cần dùng `Clock.fixed`. Test race condition nên chạy hai transaction đồng thời trên cùng resource để chứng minh chỉ một update có thể thành công.

## 19. Ví dụ luồng hoàn chỉnh: phê duyệt hoàn tiền

Bot gửi vào channel vận hành một message có nút **Approve refund**. Khi nhân viên nhấn, Slack gửi `block_actions` payload chứa app ID, workspace, user, container và action. Endpoint đọc raw body, xác minh timestamp cùng HMAC signature, parse `payload`, rồi lưu interaction command với fingerprint duy nhất và ACK trong thời hạn ba giây.

Worker resolve installation theo app/workspace, ánh xạ `user.id` sang tài khoản nội bộ và lấy refund từ database theo cả refund ID lẫn tenant. Authorization service kiểm tra actor có role phê duyệt và refund nằm trong hạn mức được phép. Service kiểm tra refund vẫn ở trạng thái `PENDING`, version chưa đổi và chưa có approval record.

Trong một transaction, hệ thống ghi approval, chuyển refund sang `APPROVED` và ghi outbox event để gửi kết quả. Unique constraint trên approval và optimistic locking ngăn hai lần bấm tạo hai lần phê duyệt. Nếu một nhân viên khác đã duyệt trước, lần bấm sau nhận kết quả “Refund đã được xử lý bởi một thao tác khác” và không thực hiện mutation thêm lần nữa.

Nếu người bấm không có quyền, command được đánh dấu `DENIED`; bot gửi phản hồi riêng tư phù hợp. Nếu workspace trong payload không khớp tenant của refund, thao tác bị từ chối mà không tiết lộ thông tin refund. Chữ ký hợp lệ không làm thay đổi các điều kiện này.

## Tài liệu tham khảo

- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: Handling user interaction](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Slack: `block_actions` payload](https://docs.slack.dev/reference/interaction-payloads/block_actions-payload/)
- [Slack: View interaction payloads](https://docs.slack.dev/reference/interaction-payloads/view-interactions-payload/)
- [Slack: Interaction payloads](https://docs.slack.dev/reference/interaction-payloads/)
- [Slack Java SDK: Interactive components](https://docs.slack.dev/tools/java-slack-sdk/guides/interactive-components/)
- [Slack Java SDK: Modals](https://docs.slack.dev/tools/java-slack-sdk/guides/modals/)
- [Spring Security: Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html)
- [Java: `Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html)
- [Java: `MessageDigest.isEqual`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html)

## Kết luận

Trước khi thay đổi dữ liệu nghiệp vụ từ một Slack interaction, ứng dụng phải xác minh chữ ký trên raw request body, kiểm tra app và installation, xác định actor bằng Slack user ID rồi kiểm tra quyền trên đúng resource và trạng thái hiện tại. `action_id`, `value`, `private_metadata`, `trigger_id` và channel context chỉ hỗ trợ định tuyến; chúng không cấp quyền nghiệp vụ. Hãy thực hiện authorization cùng state transition trong transaction, dùng idempotency và optimistic locking để chống thao tác lặp, đồng thời lưu command bền vững trước khi ACK nếu cần xử lý bất đồng bộ. Chữ ký hợp lệ là điểm bắt đầu của quy trình tin cậy, không phải lý do để bỏ qua phân quyền.
