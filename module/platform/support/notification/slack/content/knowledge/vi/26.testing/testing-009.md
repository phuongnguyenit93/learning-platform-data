# Kiểm thử chữ ký, timestamp, event lặp và quyền của người thao tác

## 1. Vì sao cần kiểm thử cả tính xác thực lẫn quyền nghiệp vụ?

Slack gửi Events API và Block Kit interaction tới backend Java/Spring qua callback. Backend phải xác minh request thực sự được Slack ký, kiểm tra timestamp để giảm nguy cơ replay, chống xử lý lặp khi Slack retry và xác minh người thao tác có quyền thực hiện hành động trên tài nguyên hiện tại.

Bốn lớp kiểm tra này giải quyết các câu hỏi khác nhau:

- **Chữ ký:** body có được tạo bởi bên giữ Signing Secret của Slack app và có bị thay đổi trên đường truyền không?
- **Timestamp:** request có nằm trong cửa sổ thời gian chấp nhận không?
- **Idempotency/replay:** callback hoặc một hành động đã được xử lý trước đó chưa?
- **Authorization:** người dùng, workspace, tenant và tài nguyên có cho phép hành động này ngay lúc xử lý không?

Một request có chữ ký hợp lệ vẫn có thể chứa hành động mà người dùng không được phép thực hiện. Một timestamp mới cũng không ngăn người dùng nhấn cùng button nhiều lần. Ngược lại, một user có quyền trong ứng dụng cũng không làm cho callback không có chữ ký trở nên đáng tin cậy.

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring dùng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để gửi thông báo tới channel hoặc thread. Bài này tập trung vào kiểm thử các callback inbound của Events API và Interactivity, cùng những kiểm tra quyền cần thiết trước khi handler thực hiện nghiệp vụ.

## 2. Ranh giới bảo mật cần kiểm thử

Một luồng callback an toàn có thứ tự rõ ràng:

1. Nhận raw HTTP body và các header Slack.
2. Giới hạn kích thước body, kiểm tra content type và header bắt buộc.
3. Xác minh timestamp và HMAC signature trên đúng raw body.
4. Parse payload sau khi chữ ký hợp lệ.
5. Xác minh app, installation, workspace và tenant.
6. Xác định event/action type thuộc allowlist.
7. Deduplicate callback bằng khóa ổn định.
8. Lưu vào durable inbox trước khi ACK.
9. Worker tải lại trạng thái nghiệp vụ mới nhất và kiểm tra quyền người thao tác.
10. Thực hiện thay đổi trong transaction hoặc với idempotency key ở hệ thống đích.
11. Ghi audit và cập nhật Slack nếu cần.

~~~mermaid
flowchart TD
    A[Slack callback] --> B[Read raw body and headers]
    B --> C{Timestamp and signature valid?}
    C -- No --> X[Reject request]
    C -- Yes --> D[Parse payload]
    D --> E{App, installation and tenant valid?}
    E -- No --> X
    E -- Yes --> F[Deduplicate and persist inbox]
    F --> G[ACK Slack]
    G --> H[Worker loads current resource]
    H --> I{Actor authorized now?}
    I -- No --> J[Audit denial]
    I -- Yes --> K[Execute idempotent action]
    K --> L[Audit result and update Slack]
~~~

Thứ tự quan trọng: không parse hoặc xử lý nghiệp vụ trước khi xác minh chữ ký; không ACK một công việc chưa được lưu bền vững nếu hệ thống cần bảo đảm không mất callback; không coi việc ACK là bằng chứng nghiệp vụ đã hoàn tất.

## 3. Xác minh chữ ký Slack trên raw body

Slack ký request HTTP bằng Signing Secret của app. Backend nhận hai header:

- X-Slack-Request-Timestamp: Unix timestamp tính bằng giây.
- X-Slack-Signature: chữ ký theo định dạng v0=....

Chuỗi cơ sở được tạo theo định dạng:

~~~text
v0:{timestamp}:{raw_request_body}
~~~

Sau đó backend tính HMAC-SHA256 bằng Signing Secret và so sánh kết quả với chữ ký nhận được bằng phép so sánh constant-time.

Phải dùng đúng raw body. Với Interactivity, body thường là form-urlencoded và có trường payload chứa JSON đã URL-encode. Chữ ký được tính trên toàn bộ body form nguyên bản, không phải riêng JSON sau khi decode. Nếu middleware parse form hoặc deserialize JSON trước verifier, body có thể bị biến đổi và chữ ký không còn khớp.

Timestamp thường được kiểm tra trong cửa sổ 5 phút theo hướng dẫn Slack để giảm replay. Đồng hồ máy chủ cần được đồng bộ NTP. Kiểm tra cả timestamp quá cũ và timestamp ở tương lai quá xa; không chỉ kiểm tra một phía.

## 4. Tách verifier khỏi controller

Verifier nên là một thành phần độc lập, nhận timestamp, signature, raw bytes và Clock. Việc inject Clock giúp test timestamp xác định, không phụ thuộc đồng hồ thực.

Ví dụ verifier rút gọn:

~~~java
public final class SlackSignatureVerifier {
    private final byte[] signingSecret;
    private final Clock clock;

    public SlackSignatureVerifier(String signingSecret, Clock clock) {
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public boolean isValid(
            String timestamp,
            String signature,
            byte[] rawBody) {

        if (timestamp == null || signature == null || rawBody == null) {
            return false;
        }

        final long requestEpoch;
        try {
            requestEpoch = Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (requestEpoch < now - 300 || requestEpoch > now + 300) {
            return false;
        }

        try {
            byte[] prefix = ("v0:" + timestamp + ":")
                .getBytes(StandardCharsets.UTF_8);
            byte[] base = new byte[prefix.length + rawBody.length];
            System.arraycopy(prefix, 0, base, 0, prefix.length);
            System.arraycopy(rawBody, 0, base, prefix.length, rawBody.length);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(base);
            String expected = "v0=" + HexFormat.of().formatHex(digest);

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8),
                signature.getBytes(StandardCharsets.UTF_8)
            );
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Cannot verify Slack signature", ex);
        }
    }
}
~~~

Đây là ví dụ cho Java 17 trở lên vì dùng HexFormat. Production code cần giới hạn kích thước raw body trước khi gọi verifier, quản lý Signing Secret bằng secret manager và không ghi secret hoặc chữ ký đầy đủ vào log. Nếu hỗ trợ nhiều Slack app, chọn đúng Signing Secret từ app/endpoint đã cấu hình; không lấy secret tùy ý từ payload chưa được xác minh.

## 5. Viết helper tạo chữ ký trong test

Test cần tự tạo chữ ký hợp lệ bằng secret giả lập. Không dùng Signing Secret production trong unit test, fixture, CI variable hoặc log.

~~~java
static String sign(
        String secret,
        String timestamp,
        byte[] rawBody) throws GeneralSecurityException {

    byte[] prefix = ("v0:" + timestamp + ":")
        .getBytes(StandardCharsets.UTF_8);
    byte[] base = new byte[prefix.length + rawBody.length];
    System.arraycopy(prefix, 0, base, 0, prefix.length);
    System.arraycopy(rawBody, 0, base, prefix.length, rawBody.length);

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(
        secret.getBytes(StandardCharsets.UTF_8),
        "HmacSHA256"
    ));

    return "v0=" + HexFormat.of().formatHex(mac.doFinal(base));
}
~~~

Dùng một Clock cố định trong test:

~~~java
private static final Instant NOW =
    Instant.parse("2026-12-13T12:00:00Z");

private static final Clock CLOCK =
    Clock.fixed(NOW, ZoneOffset.UTC);

private static final String TEST_SECRET =
    "test-only-signing-secret";
~~~

Timestamp test được tính từ NOW.getEpochSecond(). Test không nên phụ thuộc Instant.now() vì chạy qua ranh giới giây hoặc bị chậm trên CI có thể làm kết quả không ổn định.

## 6. Ma trận kiểm thử chữ ký và timestamp

| Trường hợp | Dữ liệu test | Kết quả mong đợi |
| --- | --- | --- |
| Chữ ký hợp lệ | Secret, timestamp và raw body đúng | Chấp nhận. |
| Sai secret | Ký bằng secret khác | Từ chối. |
| Body bị sửa | Ký body A, gửi body B | Từ chối. |
| Timestamp bị sửa | Ký với timestamp A, gửi header timestamp B | Từ chối. |
| Thiếu signature | Không có X-Slack-Signature | Từ chối. |
| Thiếu timestamp | Không có X-Slack-Request-Timestamp | Từ chối. |
| Timestamp sai định dạng | Chuỗi không parse được thành số | Từ chối. |
| Request quá cũ | Timestamp cũ hơn cửa sổ cho phép | Từ chối. |
| Request quá xa trong tương lai | Timestamp lớn hơn giới hạn tương lai | Từ chối. |
| Raw body khác whitespace/encoding | JSON/form được serialize lại trước khi verify | Từ chối. |
| Signature sai định dạng | Không theo cấu trúc version/signature mong đợi | Từ chối. |

Kiểm tra chính xác biên cửa sổ thời gian: timestamp cách hiện tại đúng 300 giây được xử lý theo policy đã chọn; 301 giây phải bị từ chối nếu dùng cửa sổ ±300 giây. Việc định nghĩa biên rõ ràng giúp test không mơ hồ.

## 7. Unit test verifier bằng JUnit

Ví dụ dưới đây kiểm tra chữ ký hợp lệ, body bị thay đổi và timestamp ngoài cửa sổ:

~~~java
class SlackSignatureVerifierTest {
    private static final Instant NOW =
        Instant.parse("2026-12-13T12:00:00Z");
    private static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);
    private static final String SECRET = "unit-test-secret";

    private final SlackSignatureVerifier verifier =
        new SlackSignatureVerifier(SECRET, CLOCK);

    @Test
    void acceptsValidSignatureForExactRawBody() throws Exception {
        String timestamp = Long.toString(NOW.getEpochSecond());
        byte[] body = "payload=%7B%22type%22%3A%22block_actions%22%7D"
            .getBytes(StandardCharsets.UTF_8);
        String signature = sign(SECRET, timestamp, body);

        assertTrue(verifier.isValid(timestamp, signature, body));
    }

    @Test
    void rejectsBodyChangedAfterSigning() throws Exception {
        String timestamp = Long.toString(NOW.getEpochSecond());
        byte[] signedBody = "payload=%7B%22type%22%3A%22block_actions%22%7D"
            .getBytes(StandardCharsets.UTF_8);
        byte[] receivedBody = "payload=%7B%22type%22%3A%22view_submission%22%7D"
            .getBytes(StandardCharsets.UTF_8);
        String signature = sign(SECRET, timestamp, signedBody);

        assertFalse(verifier.isValid(timestamp, signature, receivedBody));
    }

    @Test
    void rejectsTimestampOutsideAllowedWindow() throws Exception {
        String staleTimestamp =
            Long.toString(NOW.getEpochSecond() - 301);
        byte[] body = "payload=test".getBytes(StandardCharsets.UTF_8);
        String signature = sign(SECRET, staleTimestamp, body);

        assertFalse(verifier.isValid(staleTimestamp, signature, body));
    }
}
~~~

Các test bổ sung nên bao phủ sai secret, timestamp tương lai, header null, timestamp không hợp lệ, body rỗng nếu policy không cho phép và body form-urlencoded có ký tự URL-encoding. Mỗi test phải ký đúng raw bytes mà controller thực sự nhận.

## 8. Kiểm thử raw body và form-urlencoded

Với Interactivity, Slack gửi body theo dạng form-urlencoded, thường có trường payload. Verifier phải nhận raw body trước khi Spring hoặc filter parse form.

Ví dụ hai body có thể biểu diễn cùng JSON sau khi decode nhưng khác bytes:

~~~text
payload=%7B%22type%22%3A%22block_actions%22%7D
~~~

~~~text
payload=%7B%22type%22%3A%20%22block_actions%22%7D
~~~

Khoảng trắng được encode khác nhau nên chữ ký cũng khác nhau. Test cần xác minh rằng:

- Controller chuyển đúng bytes ban đầu cho verifier.
- Không có filter đọc form trước verifier.
- URL decoder chỉ chạy sau khi signature hợp lệ.
- JSON parse được thực hiện trên giá trị payload đã decode.
- Body vượt giới hạn bị từ chối trước khi parse sâu.
- Content type không đúng bị từ chối theo hợp đồng endpoint.

Không tạo chữ ký từ JSON đã parse rồi serialize lại. Test này đặc biệt quan trọng khi thay đổi servlet filter, request wrapper hoặc middleware logging.

## 9. Timestamp chống replay nhưng không thay thế deduplication

Cửa sổ timestamp ngăn một request có chữ ký cũ được phát lại sau khi hết thời hạn. Tuy nhiên, một request nguyên bản vẫn có thể bị phát lại trong cửa sổ còn hiệu lực nếu ai đó có được body và chữ ký. Slack cũng có thể gửi lại event hợp lệ khi endpoint không ACK đúng hạn.

Vì vậy cần thêm idempotency:

- Với Events API, dùng event_id làm định danh event, kết hợp app/team context khi lưu.
- Với Block Kit interactions, tạo khóa theo từng action từ các trường ổn định như team, user, message/container, action ID và action timestamp.
- Dùng unique constraint trong database để bảo vệ cả khi nhiều instance nhận cùng callback.
- Với hành động nghiệp vụ có side effect, áp dụng idempotency ở service hoặc hệ thống đích, không chỉ ở HTTP endpoint.

Timestamp kiểm tra tính mới của request. Idempotency kiểm tra callback/hành động đã được xử lý chưa. Hai cơ chế bổ sung nhau.

## 10. Deduplicate Events API bằng event_id

Events API envelope có event_id. Đây là khóa phù hợp để nhận diện một event callback khi Slack retry cùng event. Lưu event ID với app/workspace context và tạo unique constraint.

Ví dụ bảng inbox:

| Cột | Mục đích |
| --- | --- |
| app_id | Slack app nhận event. |
| team_id | Workspace của event, nếu có. |
| event_id | ID event do Slack cấp. |
| payload_hash | Dấu vết payload đã nhận, không phải secret. |
| received_at | Thời điểm nhận. |
| status | RECEIVED, PROCESSING, PROCESSED, FAILED. |
| attempt_count | Số lần worker thử xử lý. |

Khóa duy nhất có thể là (app_id, team_id, event_id) tùy mô hình installation. Nếu event có thể đến từ enterprise context không có team ID, schema cần xử lý ngữ cảnh đó rõ ràng thay vì dùng chuỗi rỗng tùy tiện.

Khi insert bị vi phạm unique constraint, coi callback là duplicate đã được ghi nhận và ACK theo policy. Không tạo một bản ghi mới chỉ vì Slack gửi retry header khác.

## 11. Deduplicate Block Kit interaction

Interaction payload không phải lúc nào cũng có event_id như Events API. Với button action, payload thường có user, action ID, action timestamp và message/container context. Có thể tạo interaction key nội bộ bằng cách ghép các trường ổn định:

~~~text
app_id
+ team_id
+ user_id
+ channel_id
+ message_ts
+ action_id
+ action_ts
~~~

Với modal submission, dùng view ID/hash và callback ID phù hợp với loại payload. Với select menu, nếu một payload có nhiều actions, lưu/deduplicate từng action hoặc lưu envelope một lần rồi xử lý từng action trong envelope.

Không chỉ dựa vào value: hai button khác nhau có thể cùng value, hoặc value có thể bị tái sử dụng giữa message. Không dùng timestamp nhận request của backend làm idempotency key vì mỗi lần retry đến server có thể có thời điểm nhận khác nhau.

Slack retry headers như X-Slack-Retry-Num và X-Slack-Retry-Reason hữu ích để quan sát lý do retry, nhưng không thay thế khóa deduplication. Không dựa vào header retry để quyết định một action có mới hay không.

## 12. Lưu inbox bền vững và ACK đúng hạn

Endpoint nên thực hiện phần công việc tối thiểu trước ACK:

1. Đọc body có giới hạn.
2. Xác minh signature/timestamp.
3. Parse cấu trúc tối thiểu và xác định app/team/event ID hoặc interaction key.
4. Insert inbox record theo unique key.
5. ACK HTTP 200 sau khi insert thành công hoặc xác định record đã tồn tại.

Worker xử lý nghiệp vụ sau đó. Với Events API và Interactivity, Slack yêu cầu endpoint phản hồi nhanh; interaction thường có mốc ACK 3 giây. Thiết kế inbox giúp endpoint không phải gọi database nghiệp vụ, dịch vụ bên ngoài hoặc Slack Web API trước khi ACK.

Nếu lưu inbox thất bại, không trả thành công giả. Trả lỗi phù hợp để Slack có thể retry theo cơ chế của họ. Khi retry đến, unique constraint và trạng thái inbox phải ngăn việc tạo side effect trùng.

## 13. Kiểm thử deduplication và xử lý đồng thời

Không chỉ test hai request tuần tự. Trong production, nhiều pod có thể nhận callback lặp gần như cùng lúc. Test cần kiểm tra:

- Cùng event ID gửi hai lần tuần tự chỉ tạo một inbox record.
- Cùng event ID gửi đồng thời từ hai thread chỉ một insert thành công.
- Hai event ID khác nhau vẫn được lưu độc lập.
- Retry sau khi worker đã xử lý không thực hiện nghiệp vụ lần hai.
- Worker crash sau khi claim được phục hồi qua lease/visibility timeout.
- Worker crash sau side effect nhưng trước khi đánh dấu PROCESSED được xử lý bằng idempotency của nghiệp vụ.
- Một interaction payload chứa nhiều action được xử lý đúng số action và không trùng.

Với database hỗ trợ transaction và unique constraint, dùng integration test với database cùng loại production nếu có thể. Mock repository đơn thuần không chứng minh được tính duy nhất dưới concurrency.

## 14. Phân biệt xác minh chữ ký với authorization

Chữ ký hợp lệ chứng minh request khớp với Signing Secret của Slack app và body không bị thay đổi sau khi ký. Nó không chứng minh người dùng có quyền phê duyệt, nhận ticket, thay đổi severity hoặc chạy lại job.

Authorization phải kiểm tra dữ liệu hiện tại trong ứng dụng:

- App ID và installation có được hệ thống chấp nhận không?
- Workspace/team có khớp tenant đã cài app không?
- User ID có ánh xạ tới người dùng nội bộ đang hoạt động không?
- Người dùng có vai trò/quyền phù hợp với hành động không?
- Tài nguyên có thuộc tenant và phạm vi truy cập của người đó không?
- Channel/message/thread có phải ngữ cảnh đã được ứng dụng tạo hoặc cho phép không?
- Trạng thái nghiệp vụ hiện tại có cho phép chuyển trạng thái không?
- Action ID và value có nằm trong schema/allowlist hợp lệ không?

Kiểm tra quyền ngay lúc worker thực thi. Quyền có thể thay đổi giữa lúc message được đăng và lúc người dùng nhấn button.

## 15. Kiểm thử workspace, installation và tenant isolation

Một ứng dụng multi-workspace phải đảm bảo callback của workspace A không thể thao tác trên dữ liệu workspace B.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| app_id không thuộc app đang phục vụ | Từ chối hoặc đưa vào quarantine theo policy. |
| team_id chưa có installation active | Không xử lý nghiệp vụ. |
| team_id ánh xạ tới tenant khác với resource | Từ chối. |
| installation đã revoked/disabled | Từ chối action và không gửi qua credential đó. |
| enterprise/team context không hợp lệ | Từ chối hoặc yêu cầu mapping rõ ràng. |
| Channel không nằm trong destination allowlist | Không thực hiện action. |
| Message không do app tạo hoặc không nằm trong context được phép | Không cho phép thao tác nhạy cảm. |

Không tin installation ID do client hoặc payload tùy ý cung cấp. Backend phải tìm installation từ app/team context đã xác minh và dùng mapping nội bộ. Nếu app hỗ trợ Enterprise Grid hoặc org installation, thiết kế resolver phải phân biệt enterprise ID, team ID và authorization context theo payload thật.

## 16. Kiểm thử quyền của người thao tác

Người nhấn button có thể không còn là thành viên nhóm, đã bị vô hiệu hóa tài khoản hoặc đã mất quyền quản lý resource. Vì vậy, kiểm tra user ID trong payload với hệ thống identity nội bộ và kiểm tra role/policy hiện tại.

| Actor | Resource | Action | Kết quả |
| --- | --- | --- | --- |
| Người được phân công | Ticket thuộc nhóm mình | Nhận xử lý | Cho phép nếu ticket vẫn chưa có owner. |
| Người ngoài tenant | Ticket tenant khác | Nhận xử lý | Từ chối. |
| User đã disabled | Ticket trong tenant cũ | Nhận xử lý | Từ chối. |
| Nhân viên thường | Yêu cầu chỉ admin được duyệt | Approve | Từ chối. |
| Admin hợp lệ | Yêu cầu đang chờ duyệt | Approve | Cho phép nếu mọi điều kiện khác hợp lệ. |
| User từng có quyền nhưng đã bị thu hồi | Ticket đang mở | Thay owner | Từ chối. |
| User có quyền lúc message gửi nhưng resource đã đóng | Ticket đã RESOLVED | Nhận xử lý | Từ chối do trạng thái hiện tại. |

Không dựa vào việc button chỉ được hiển thị cho admin. Giao diện có thể cũ, bị forward hoặc người dùng có thể gọi lại callback. Backend là nơi thực thi authorization cuối cùng.

## 17. Kiểm tra action_id, value và trạng thái tài nguyên

Action ID cần được định tuyến qua allowlist. Không dùng giá trị từ payload để gọi bean, class hoặc method tùy ý.

Value là dữ liệu đầu vào do ứng dụng đã đặt trong Block Kit, nhưng payload vẫn cần được xác minh với database. Ví dụ button mang ticket ID CS-2048; worker phải tải ticket, kiểm tra tenant, trạng thái và quyền user. Không tin ticket ID chỉ vì nó đến từ message do app từng gửi.

Các test nên bao gồm:

- action_id không tồn tại trong registry.
- action_id hợp lệ nhưng value sai định dạng.
- value trỏ tới resource đã xóa.
- resource thuộc tenant khác.
- resource đã chuyển trạng thái sau khi message được đăng.
- user có quyền đọc nhưng không có quyền thay đổi.
- action đã hết hiệu lực hoặc message cũ không còn được phép tương tác.
- cùng action được nhấn hai lần với action timestamp khác nhau.

Nếu thao tác thay đổi trạng thái, dùng optimistic locking hoặc conditional update. Ví dụ chỉ cho phép chuyển ticket từ UNASSIGNED sang ASSIGNED khi version và trạng thái hiện tại vẫn khớp. Hai người cùng nhấn nhận ticket thì chỉ một người thành công.

## 18. Ví dụ service authorization có thể kiểm thử

Tách authorization thành service để test độc lập:

~~~java
public class TicketActionAuthorization {
    private final InstallationRepository installations;
    private final UserDirectory users;
    private final TicketRepository tickets;
    private final TicketPolicy policy;

    public TicketActionAuthorization(
            InstallationRepository installations,
            UserDirectory users,
            TicketRepository tickets,
            TicketPolicy policy) {
        this.installations = installations;
        this.users = users;
        this.tickets = tickets;
        this.policy = policy;
    }

    public Ticket requireAssignable(
            String teamId,
            String slackUserId,
            String ticketId) {

        SlackInstallation installation =
            installations.findActiveByTeamId(teamId)
                .orElseThrow(AccessDeniedException::new);

        InternalUser actor =
            users.findActiveBySlackIdentity(
                installation.id(), slackUserId)
                .orElseThrow(AccessDeniedException::new);

        Ticket ticket = tickets.findById(ticketId)
            .orElseThrow(ResourceNotFoundException::new);

        if (!ticket.tenantId().equals(installation.tenantId())) {
            throw new AccessDeniedException("Tenant mismatch");
        }

        if (!policy.canAssign(actor, ticket)) {
            throw new AccessDeniedException("Actor cannot assign ticket");
        }

        if (ticket.status() != TicketStatus.UNASSIGNED) {
            throw new InvalidTicketStateException(ticket.status());
        }

        return ticket;
    }
}
~~~

Đây là ví dụ kiến trúc. Hệ thống thực tế cần xử lý enterprise installation, membership, role và policy cụ thể. Tránh trả thông tin chi tiết về resource tenant khác trong response cho actor không có quyền; audit nội bộ có thể ghi lý do chi tiết hơn.

## 19. Unit test authorization bằng JUnit và Mockito

Ví dụ kiểm tra user không có quyền không thể nhận ticket:

~~~java
@ExtendWith(MockitoExtension.class)
class TicketActionAuthorizationTest {
    @Mock InstallationRepository installations;
    @Mock UserDirectory users;
    @Mock TicketRepository tickets;
    @Mock TicketPolicy policy;

    @Test
    void deniesActorWithoutAssignmentPermission() {
        var installation = activeInstallation("T-1", "tenant-a");
        var actor = activeUser("U-1");
        var ticket = unassignedTicket("CS-2048", "tenant-a");

        when(installations.findActiveByTeamId("T-1"))
            .thenReturn(Optional.of(installation));
        when(users.findActiveBySlackIdentity(
                installation.id(), "U-1"))
            .thenReturn(Optional.of(actor));
        when(tickets.findById("CS-2048"))
            .thenReturn(Optional.of(ticket));
        when(policy.canAssign(actor, ticket)).thenReturn(false);

        var authorization = new TicketActionAuthorization(
            installations, users, tickets, policy);

        assertThrows(
            AccessDeniedException.class,
            () -> authorization.requireAssignable(
                "T-1", "U-1", "CS-2048")
        );
    }
}
~~~

Các helper tạo installation/user/ticket chỉ là fixture test. Viết thêm test cho tenant mismatch, user inactive, installation revoked, resource không tồn tại, trạng thái đã thay đổi và policy cho phép. Kiểm tra service không gọi repository hoặc side effect không cần thiết sau khi một bước authorization đã thất bại.

## 20. Kiểm thử endpoint bằng Spring MockMvc

MockMvc có thể kiểm tra controller giữ nguyên raw body, đọc đúng header, trả status phù hợp và không đưa payload chưa xác minh vào inbox.

Một bộ test endpoint nên xác minh:

- Request không có signature trả 401/403 theo policy và không lưu inbox.
- Signature sai trả lỗi và không parse/dispatch payload.
- Timestamp cũ hoặc tương lai quá xa bị từ chối.
- Signature hợp lệ được lưu inbox rồi trả 200.
- Gửi lại cùng event ID trả 200 nhưng chỉ có một inbox record.
- Inbox storage lỗi không trả ACK thành công giả.
- Body quá lớn bị từ chối trước khi parse.
- Content type sai bị từ chối.
- Retry headers được ghi nhận an toàn nhưng không quyết định idempotency.

Khi test raw body, dùng đúng byte array và tính signature trên chính byte array đó. Không tạo body qua object JSON serializer sau khi ký, vì serializer có thể thay đổi whitespace hoặc thứ tự field.

## 21. Kiểm thử end-to-end và kiểm thử hệ thống đích

Một test end-to-end trong Slack test workspace có thể xác minh cấu hình app, callback endpoint, signature, payload và response. Tuy nhiên, phần lớn ma trận chữ ký, replay và authorization nên chạy tự động bằng test fixture để nhanh và lặp lại được.

Các lớp test phù hợp:

- **Unit test:** verifier, timestamp policy, idempotency key builder, action router và authorization policy.
- **Spring slice test:** controller, raw-body handling, HTTP status, inbox interaction và security filter.
- **Database integration test:** unique constraint, concurrent insert, lease recovery và optimistic locking.
- **Transport integration test:** mock Slack API bằng WireMock hoặc mock server để kiểm tra chat.update, chat.postMessage và lỗi API.
- **Slack workspace test:** xác minh cấu hình Interactivity/Events API và payload thực tế trên app thử nghiệm.
- **Security test:** tenant isolation, revoked installation, user role change, invalid action và payload tampering.

Không cần gọi Slack thật trong mọi unit test. Dùng secret giả lập và mock server; chỉ dùng workspace test cho những hành vi mà mock không thể chứng minh, chẳng hạn cấu hình callback và schema payload thực tế.

## 22. Bảo đảm audit và không rò rỉ dữ liệu trong test

Khi action bị từ chối hoặc được thực hiện, audit record nên ghi các thông tin cần truy nguyên:

- Interaction/event ID nội bộ hoặc khóa dedup.
- App, installation và workspace reference.
- Actor Slack user ID đã được ánh xạ nội bộ.
- Action ID đã chuẩn hóa.
- Resource reference nội bộ.
- Kết quả ALLOWED/DENIED/FAILED và lý do phân loại.
- Thời điểm, trace ID và worker/instance xử lý.

Không ghi Signing Secret, bot token, webhook URL, response_url, trigger_id hoặc toàn bộ payload có thể chứa dữ liệu riêng tư. Test redaction phải tìm các giá trị secret giả trong log output và xác minh chúng không xuất hiện.

Trong CI, dùng Signing Secret giả, bot token giả và workspace ID giả. Nếu một test thất bại, output chỉ nên chứa tên case, loại lỗi và correlation ID test; không dump toàn bộ request/headers.

## 23. Checklist kiểm thử trước production

- [ ] Verifier kiểm tra HMAC-SHA256 trên raw body chính xác.
- [ ] Test bao phủ signature đúng/sai, body tampering và header thiếu.
- [ ] Timestamp cũ, tương lai và sai định dạng bị từ chối.
- [ ] Đồng hồ test được cố định bằng Clock; production clock được đồng bộ.
- [ ] Form-urlencoded payload được verify trước URL decode/JSON parse.
- [ ] Body có giới hạn kích thước và content type được kiểm tra.
- [ ] Events API deduplicate bằng event_id và unique constraint.
- [ ] Interactions có khóa dedup theo action context; business side effect có idempotency riêng.
- [ ] Retry cùng payload không tạo side effect lần hai.
- [ ] Concurrent callback được kiểm tra với database thật hoặc loại tương đương.
- [ ] App ID, team/workspace, installation và tenant được xác minh.
- [ ] User ID được ánh xạ tới identity nội bộ đang hoạt động.
- [ ] Quyền actor và trạng thái resource được kiểm tra tại thời điểm thực thi.
- [ ] action_id nằm trong allowlist; value được validate và tải lại từ database.
- [ ] Optimistic locking/conditional update ngăn hai thao tác cạnh tranh.
- [ ] Inbox được lưu trước ACK; worker xử lý bất đồng bộ.
- [ ] Audit denial/success có đủ ngữ cảnh nhưng không chứa secret.
- [ ] Test không sử dụng credential production hoặc payload dữ liệu thật.

## 24. Nguyên tắc cần ghi nhớ

Chữ ký xác minh nguồn gốc và tính toàn vẹn của callback; timestamp giới hạn tuổi request; idempotency ngăn event/action bị xử lý lặp; authorization xác định người thao tác có quyền trên tài nguyên hiện tại hay không. Không cơ chế nào thay thế cơ chế còn lại.

Trong Java/Spring, inject Clock để test timestamp ổn định, ký test fixture bằng secret giả, xác minh raw bytes trước khi parse form/JSON, lưu inbox theo unique key và ACK nhanh. Với Events API, dùng event_id; với interaction, tạo khóa từ action context và bảo vệ side effect bằng idempotency nghiệp vụ. Worker phải xác minh app, installation, workspace, tenant, user, resource, action allowlist và trạng thái mới nhất trước khi thực hiện. Kiểm thử cả request giả mạo, replay, retry, concurrency và quyền bị thu hồi giúp hệ thống Slack notification an toàn khi chạy nhiều instance và nhiều workspace.
