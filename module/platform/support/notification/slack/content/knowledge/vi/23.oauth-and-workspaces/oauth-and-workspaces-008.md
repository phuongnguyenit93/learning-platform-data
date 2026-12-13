# App bị gỡ, quyền bị thu hồi và dừng tác vụ gửi của installation

Một Slack installation có thể ngừng hoạt động vì workspace gỡ app, người dùng thu hồi token, admin thay đổi quyền hoặc credential bị vô hiệu hóa. Khi đó, ứng dụng Java/Spring phải dừng gửi thông báo cho đúng installation, xóa hoặc vô hiệu hóa token tương ứng và ngăn worker tiếp tục retry bằng credential đã mất hiệu lực.

Điểm quan trọng là **thu hồi một token không luôn đồng nghĩa gỡ toàn bộ app khỏi workspace**. Slack phân biệt `tokens_revoked` với `app_uninstalled`, và API `auth.revoke` với `apps.uninstall`. Nếu xử lý mọi trường hợp như một lần uninstall toàn bộ, ứng dụng có thể xóa nhầm quyền của các user khác. Nếu chỉ xóa token mà không dừng queue, worker sẽ tiếp tục gửi và tạo lỗi liên tục.

## 1. Phân biệt token bị thu hồi và app bị gỡ

Slack cung cấp hai Events API event quan trọng:

| Event | Ý nghĩa | Phạm vi xử lý |
|---|---|---|
| `tokens_revoked` | Một hoặc nhiều API token của app đã bị thu hồi | Xác định đúng user/bot token bị thu hồi trong workspace rồi vô hiệu hóa các record tương ứng |
| `app_uninstalled` | App đã được gỡ hoàn toàn khỏi workspace installation | Vô hiệu hóa toàn bộ installation và mọi token/credential thuộc installation đó |

`tokens_revoked` có trường `tokens` với hai mảng `oauth` và `bot`. Các phần tử trong hai mảng là **Slack user ID**, không phải giá trị token. `team_id` ở event wrapper xác định workspace liên quan; `api_app_id` xác định Slack app.

`app_uninstalled` là event báo app đã được gỡ hoàn toàn; Slack chỉ xem installation là đã uninstall khi token user và bot cuối cùng của app trong workspace đã bị thu hồi. Event này không cần OAuth scope bổ sung, nhưng ứng dụng phải đăng ký nhận event qua Events API. Slack cho biết thứ tự `app_uninstalled` và `tokens_revoked` không được bảo đảm: có thể nhận `tokens_revoked` sau `app_uninstalled`.

### Ví dụ `tokens_revoked`

```json
{
  "type": "event_callback",
  "team_id": "T0123456789",
  "api_app_id": "A0123456789",
  "event_id": "Ev0123456789",
  "event_time": 1797163200,
  "event": {
    "type": "tokens_revoked",
    "tokens": {
      "oauth": ["U0123456789"],
      "bot": ["U0987654321"]
    }
  }
}
```

Ví dụ này báo token user của `U0123456789` và bot user `U0987654321` bị thu hồi trong workspace `T0123456789`. Payload không gửi access token hoặc refresh token thực tế. Ứng dụng phải dùng workspace ID và user ID để tìm đúng bản ghi token đã lưu.

### Ví dụ `app_uninstalled`

```json
{
  "type": "event_callback",
  "team_id": "T0123456789",
  "api_app_id": "A0123456789",
  "event_id": "Ev9876543210",
  "event_time": 1797163300,
  "event": {
    "type": "app_uninstalled"
  }
}
```

Event này áp dụng cho installation của app trong workspace được nêu ở wrapper. Khi nhận được, hệ thống cần dừng toàn bộ tác vụ gửi thuộc installation đó.

## 2. Phân biệt `auth.revoke` và `apps.uninstall`

Hai Web API method có tác động khác nhau:

| Method | Mục đích | Tác động |
|---|---|---|
| `auth.revoke` | Thu hồi một access token | Vô hiệu hóa token được chỉ định; với token rotation, có thể thu hồi một token mà không gỡ toàn bộ installation |
| `apps.uninstall` | Gỡ app khỏi một installation | Gỡ app khỏi workspace và thu hồi tất cả token thuộc installation đó |

Với app không bật token rotation, `auth.revoke` thường thu hồi authorization tương ứng và có thể khiến user/team phải cài đặt hoặc authorize lại. Với app bật token rotation, Slack mô tả `auth.revoke` là thu hồi một token riêng lẻ trong khi installation vẫn tồn tại; event có thể tiếp tục được gửi và token mới có thể được tạo lại qua luồng phù hợp.

`apps.uninstall` là lựa chọn khi muốn gỡ hoàn toàn app khỏi một installation. Không dùng `auth.revoke` như cách thay thế `apps.uninstall` nếu mục tiêu là xóa toàn bộ cài đặt. Ngược lại, không gọi uninstall toàn bộ chỉ vì một user token bị thu hồi.

Khi thu hồi bot token, bot user có thể bị vô hiệu hóa và bị xóa khỏi channel memberships; Incoming Webhooks gắn với bot token đó cũng có thể bị loại bỏ. Vì vậy, nếu ứng dụng dùng webhook URL, cần quản lý vòng đời webhook cùng installation/token record và không tiếp tục gửi bằng URL đã mất hiệu lực.

## 3. Quyền OAuth bị thiếu khác với token bị thu hồi

Một API call thất bại không phải lúc nào cũng là uninstall. Cần phân biệt:

| Dấu hiệu | Ý nghĩa có thể | Hành động |
|---|---|---|
| `missing_scope` | Token còn được nhận diện nhưng không có scope method yêu cầu | Kiểm tra scope đã cấp, cập nhật OAuth consent/installation theo quy trình rồi dùng token có quyền mới |
| `no_permission`, `access_denied` | Workspace, channel hoặc resource policy không cho phép thao tác | Kiểm tra quyền admin, channel membership và chính sách workspace |
| `invalid_auth`, `token_revoked` | Token sai, đã bị thu hồi hoặc không còn hiệu lực | Dừng request bằng token đó, kiểm tra token store và luồng reauthorization |
| `account_inactive` | User hoặc workspace liên quan không còn hoạt động | Vô hiệu hóa đúng token/installation và xác minh trạng thái account |
| HTTP 429 / `ratelimited` | Rate limit, không phải thu hồi quyền | Chờ theo `Retry-After`; không xóa token |
| HTTP 5xx / timeout | Lỗi dịch vụ hoặc kết nối | Retry có giới hạn; không kết luận app đã bị gỡ |

`missing_scope` thường yêu cầu cập nhật scope và hoàn tất quy trình cấp quyền/cài đặt lại phù hợp; retry cùng token không tự thêm quyền. `token_revoked` cần dừng sử dụng token đó. Không tự động gán mọi lỗi 401/403 thành `app_uninstalled`, vì proxy, policy và scope có thể tạo ra cùng nhóm HTTP status.

## 4. Đăng ký nhận event thu hồi và gỡ app

Trong Slack app settings, bật Events API và đăng ký:

- `tokens_revoked` để biết token nào bị thu hồi.
- `app_uninstalled` để biết installation đã bị gỡ hoàn toàn.

Hai event không yêu cầu scope OAuth bổ sung theo reference hiện hành, nhưng vẫn cần cấu hình transport nhận Events API (HTTP Request URL hoặc Socket Mode) và xử lý acknowledgment đúng giao thức. Nếu dùng HTTP mode, xác minh chữ ký request bằng Signing Secret. Nếu dùng Socket Mode, xác nhận envelope bằng `envelope_id` trên WebSocket.

Events API delivery có thể dừng ngay khi app bị uninstall hoặc token bị thu hồi. Vì vậy, event là tín hiệu dọn dẹp quan trọng nhưng không phải cơ chế duy nhất bảo đảm trạng thái local luôn đúng. Cần thêm nhánh xử lý khi API trả `token_revoked`, `invalid_auth` hoặc khi token refresh thất bại.

Không phụ thuộc vào thứ tự hai event. Handler phải idempotent: nhận `tokens_revoked` trước hay sau `app_uninstalled` đều đưa installation về trạng thái an toàn mà không tạo lại credential đã bị vô hiệu hóa.

## 5. Bật built-in revocation handlers trong Bolt for Java

Bolt for Java cung cấp handler mặc định cho `tokens_revoked` và `app_uninstalled`. Để dùng chúng, đăng ký `InstallationService` rồi bật handler:

```java
App app = new App(appConfig);

InstallationService installationService = new MyInstallationService();
app.service(installationService);

app.enableTokenRevocationHandlers();
```

Lời gọi `enableTokenRevocationHandlers()` tương đương đăng ký default handler cho `TokensRevokedEvent` và `AppUninstalledEvent`. Các handler mặc định tích hợp với phương thức xóa installation trong `InstallationService`.

Custom `InstallationService` cần triển khai các thao tác xóa phù hợp:

- `deleteBot(Bot bot)` để xóa bot installation/token record liên quan.
- `deleteInstaller(Installer installer)` để xóa installer/user token record liên quan.
- `deleteAll(String enterpriseId, String teamId)` để xóa toàn bộ dữ liệu installation của workspace/enterprise khi app bị gỡ.

Các phương thức lưu và tìm installation phải sử dụng cùng khóa enterprise/team/user đã dùng khi cài app. Nếu `deleteBot` hoặc `deleteInstaller` chỉ xóa cache mà không xóa dữ liệu bền vững, token có thể được nạp lại từ database sau khi restart.

### Khi nào cần custom handler?

Built-in handler phù hợp khi hành vi xóa installation của ứng dụng khớp với quy tắc mặc định. Nếu ứng dụng cần giữ audit tombstone, hủy outbox/queue, dừng scheduler, thu hồi webhook secret hoặc cập nhật trạng thái nghiệp vụ, có thể cần custom handler hoặc mở rộng service để thực hiện các bước đó trong transaction.

Không đăng ký đồng thời built-in handler và custom handler cho cùng event theo cách khiến cùng record bị xóa hoặc side effect chạy hai lần. Chọn một luồng xử lý rõ ràng, hoặc bọc các thao tác bổ sung bằng cơ chế idempotent.

## 6. Thiết kế trạng thái installation trong database

Không biểu diễn mọi trạng thái bằng việc token có/không có. Một installation có thể tồn tại nhưng một user token đã bị thu hồi; một bot token có thể bị thu hồi trong khi token khác vẫn còn; hoặc toàn bộ app đã bị gỡ.

Các trạng thái nội bộ gợi ý:

| Trạng thái | Ý nghĩa | Có được gửi notification mới? |
|---|---|---|
| `ACTIVE` | Installation hợp lệ, token cần thiết còn sử dụng được | Có |
| `TOKEN_REVOKED` | Một token cụ thể đã bị thu hồi | Không dùng token đó; token khác chỉ tiếp tục nếu nghiệp vụ cho phép |
| `SCOPE_BLOCKED` | Token còn hiệu lực nhưng thiếu scope cần thiết | Không gửi method cần scope thiếu |
| `UNINSTALLING` | Đang dừng job và dọn dữ liệu sau tín hiệu uninstall | Không |
| `UNINSTALLED` | App đã bị gỡ khỏi installation | Không |
| `REAUTH_REQUIRED` | Cần OAuth/reinstall để khôi phục quyền | Không cho tới khi hoàn tất reauthorization |
| `DISABLED` | Admin hoặc vận hành chủ động tắt gửi cho installation | Không |

Với token rotation và nhiều user token, nên lưu trạng thái theo từng token record, đồng thời có trạng thái tổng installation. Một bot token bị thu hồi không nên xóa user token khác nếu event chỉ chỉ ra bot user ID đó. `app_uninstalled` mới là tín hiệu dừng toàn bộ installation.

Ví dụ schema:

```sql
CREATE TABLE slack_installation (
    installation_id      VARCHAR(128) PRIMARY KEY,
    app_id               VARCHAR(64) NOT NULL,
    enterprise_id        VARCHAR(64),
    team_id              VARCHAR(64),
    status               VARCHAR(24) NOT NULL,
    generation           BIGINT NOT NULL,
    installed_at         TIMESTAMP WITH TIME ZONE,
    revoked_at           TIMESTAMP WITH TIME ZONE,
    revocation_event_id  VARCHAR(128),
    updated_at           TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE slack_token_record (
    token_record_id      VARCHAR(128) PRIMARY KEY,
    installation_id      VARCHAR(128) NOT NULL,
    token_type           VARCHAR(16) NOT NULL,
    user_id              VARCHAR(64),
    status               VARCHAR(24) NOT NULL,
    access_token_cipher  TEXT,
    refresh_token_cipher TEXT,
    expires_at           TIMESTAMP WITH TIME ZONE,
    revoked_at           TIMESTAMP WITH TIME ZONE
);
```

Schema chỉ minh họa. Hãy đặt unique key theo app, enterprise/team và user/token type phù hợp với mô hình installation của ứng dụng. Không lưu token plaintext; khi token bị thu hồi, xóa ciphertext hoặc chuyển sang kho quarantine được bảo vệ theo chính sách audit.

## 7. Xử lý `tokens_revoked` theo đúng user ID

Event `tokens_revoked` không chứa chuỗi token. Nó chứa các danh sách user ID bị ảnh hưởng. Do đó, cần tra cứu theo `team_id`, app ID, token type và user ID.

Quy trình:

1. Xác minh event đã đến qua transport hợp lệ (HTTP signature hoặc Socket Mode session).
2. Deduplicate bằng `event_id`.
3. Đọc `team_id`, `api_app_id` và hai danh sách `tokens.oauth`/`tokens.bot`.
4. Tìm token record tương ứng trong đúng workspace installation.
5. Đánh dấu token record bị thu hồi và xóa token ciphertext/cache/refresh lease liên quan.
6. Hủy hoặc chặn các job cần token vừa bị thu hồi.
7. Nếu không còn token hợp lệ đáp ứng delivery mode, đặt installation ở `REAUTH_REQUIRED`.
8. Ghi audit metadata như event ID, user ID, token type và thời điểm; không ghi token value.

Không suy ra token string từ user ID. Không xóa tất cả token của workspace chỉ vì một user token bị thu hồi. Với bot token, `tokens.bot` chứa bot user ID; hãy map chính xác tới bot record của installation.

## 8. Xử lý `app_uninstalled` và dừng toàn bộ installation

Khi nhận `app_uninstalled`, ứng dụng phải ngăn mọi tác vụ gửi mới cho installation liên quan. Một luồng xử lý an toàn có thể gồm:

1. Tạo tombstone uninstall theo `api_app_id`, `team_id` và enterprise context.
2. Chuyển installation sang `UNINSTALLING` hoặc `UNINSTALLED` trong transaction.
3. Tăng `generation` để vô hiệu hóa job/worker đang giữ generation cũ.
4. Đánh dấu mọi bot/user token thuộc installation là revoked và xóa cache.
5. Xóa refresh lease, refresh job và các secret webhook không còn hợp lệ.
6. Hủy các notification job chưa gửi, retry job và scheduled task do ứng dụng quản lý.
7. Dừng các worker đang chờ gửi và từ chối claim job mới cho installation.
8. Giữ audit tombstone và lịch sử delivery tối thiểu theo retention policy.

Không xóa dữ liệu nghiệp vụ như incident/ticket chỉ vì Slack app bị gỡ. Chỉ xóa hoặc vô hiệu hóa credential và liên kết Slack; giữ dữ liệu nguồn theo chính sách retention của sản phẩm.

### Dừng queue không chỉ là xóa token

Nếu worker đã lấy job khỏi queue trước khi uninstall event đến, xóa token trong database không đảm bảo worker đó dừng lại. Mỗi job cần gắn `installation_id` và `installation_generation`. Trước khi gửi, worker kiểm tra installation vẫn `ACTIVE` và generation còn khớp. Khi uninstall, tăng generation; worker cầm job cũ sẽ bị chặn.

```mermaid
flowchart TD
    A[Nhận app_uninstalled] --> B[Deduplicate event_id]
    B --> C[Transaction: mark UNINSTALLING]
    C --> D[Increase installation generation]
    D --> E[Revoke token records và clear cache]
    E --> F[Cancel pending/retry jobs]
    F --> G[Stop schedulers và reject new claims]
    G --> H[Mark UNINSTALLED + retain tombstone]
    H --> I[Worker kiểm tra status/generation trước send]
    I --> J[Job generation cũ bị chặn]
```

Một request đã gửi tới Slack trước thời điểm uninstall có thể đang ở trạng thái không xác định. Không thể thu hồi một message đã được Slack chấp nhận chỉ bằng cách dừng worker. Ghi trạng thái `UNKNOWN` khi không biết request đã tới Slack chưa và không retry sau khi installation bị gỡ.

## 9. Hủy notification job và lịch gửi

Ứng dụng thường có nhiều lớp lập lịch:

- Job nằm trong database/outbox hoặc message queue của ứng dụng.
- Retry job đang chờ `Retry-After`.
- Scheduled task trong Spring scheduler.
- Scheduled message đã được tạo trên Slack bằng `chat.scheduleMessage`.

Khi installation bị gỡ, hủy/chặn tất cả job do ứng dụng quản lý trước khi worker gửi. Với message đã được lên lịch trực tiếp trên Slack, đó là tài nguyên riêng của Slack. Nếu token vẫn còn hiệu lực và lịch còn pending, có thể dùng `chat.deleteScheduledMessage` theo đúng `channel` và `scheduled_message_id`. Nếu app đã bị uninstall và token bị thu hồi, ứng dụng có thể không còn quyền gọi method hủy; không giả định việc xóa token local sẽ tự hủy mọi scheduled message phía Slack. Ghi nhận các lịch chưa đối soát và chuyển cho owner/admin xử lý qua quy trình phù hợp.

Với Incoming Webhooks, webhook URL gắn với installation/bot token cũng cần được vô hiệu hóa trong secret store. Không để worker tiếp tục dùng một URL cũ sau khi nhận tín hiệu thu hồi. Không log URL để chẩn đoán.

## 10. Ngăn worker gửi bằng credential cũ

Một thiết kế queue an toàn nên kiểm tra installation ngay trước khi thực hiện request:

```java
public void process(NotificationJob job) {
    InstallationSnapshot snapshot = installationRepository
        .findSnapshot(job.installationId())
        .orElseThrow(InstallationUnavailableException::new);

    if (snapshot.status() != InstallationStatus.ACTIVE) {
        deliveryRepository.markSuppressed(job.id(), "installation_inactive");
        return;
    }

    if (snapshot.generation() != job.installationGeneration()) {
        deliveryRepository.markSuppressed(job.id(), "stale_installation_generation");
        return;
    }

    TokenCredential credential = tokenProvider.getCurrentCredential(
        job.installationId(), job.tokenType(), job.userId());

    slackSender.send(credential, job);
}
```

Đây là mẫu cấu trúc; kiểu snapshot, repository và sender là abstraction do ứng dụng định nghĩa. Cần kiểm tra trạng thái đủ gần thời điểm gửi để giảm race giữa lần đọc và request. Với thao tác nhạy cảm, có thể dùng lease/claim theo installation hoặc fencing token. Không giữ database transaction mở trong lúc chờ HTTP request Slack.

### Xử lý request đang in-flight

Nếu uninstall xảy ra khi HTTP request đã bắt đầu:

- Nếu Slack trả `ok: true`/webhook `200 ok`, ghi nhận message đã được chấp nhận; không thể giả vờ thao tác chưa xảy ra.
- Nếu Slack trả `token_revoked`/`invalid_auth`, chặn token và dừng các lần gửi tiếp theo.
- Nếu timeout khiến không rõ Slack đã nhận request chưa, đánh dấu `UNKNOWN` và không retry sau khi installation bị vô hiệu hóa.
- Không tự chuyển sang token của user khác hoặc workspace khác để hoàn thành job.

## 11. Xử lý lỗi xác thực như một tín hiệu dự phòng

Events API là tín hiệu chính để cập nhật trạng thái, nhưng ứng dụng cũng cần bảo vệ khi request Web API trả lỗi xác thực:

| Kết quả | Phản ứng |
|---|---|
| `token_revoked` | Đánh dấu đúng token record bị thu hồi; ngừng sử dụng và ngừng retry bằng token đó |
| `invalid_auth` | Kiểm tra secret store, token version, installation và khả năng refresh/re-authorize; không lập tức xóa toàn installation nếu chưa xác minh |
| `account_inactive` | Đánh dấu token/account liên quan không hoạt động và yêu cầu xử lý installation phù hợp |
| `missing_scope` | Đặt `SCOPE_BLOCKED` cho method cần scope; không coi là uninstall |
| `not_in_channel` | Giữ installation nếu token còn hợp lệ; xử lý membership/channel riêng |
| `ratelimited` | Giữ token; chờ theo `Retry-After` |

Nếu API trả `token_revoked` cho bot token, không gửi tiếp bằng token đó. Nếu app còn user token hợp lệ, chỉ chuyển delivery mode sang user token khi sản phẩm đã thiết kế, người dùng đã đồng ý và scope phù hợp; không tự động fallback để né quyết định thu hồi.

## 12. Reinstall và tạo installation generation mới

Sau khi app bị gỡ hoặc token không thể khôi phục, người dùng/admin cần hoàn tất OAuth installation/authorization lại. Khi nhận callback OAuth thành công:

1. Xác định app, enterprise/workspace và user/installer mới.
2. Xác minh state/redirect và hoàn tất OAuth exchange.
3. Lưu token mới cùng scope, refresh token và expiry nếu token rotation bật.
4. Tạo installation generation mới hoặc trạng thái `ACTIVE` mới sau khi token pair đã lưu thành công.
5. Cập nhật channel mapping và webhook configuration theo installation mới.
6. Khởi động lại các job được phép và còn hiệu lực; không tự replay mọi job cũ.
7. Giữ tombstone của installation cũ để event đến trễ không thể xóa nhầm installation mới.

### Xử lý event đến trễ sau khi reinstall

Do `app_uninstalled` và `tokens_revoked` có thể đến không theo thứ tự, một event cũ có thể đến sau khi user đã cài lại app. Nếu chỉ match `team_id` và xóa record hiện tại, handler có thể xóa nhầm token pair mới.

Lưu `installation_generation`, `installed_at`, `event_time` và `event_id`. Khi xử lý event, so sánh thời điểm event với thời điểm cài đặt/generation hiện tại. Không áp dụng một revocation event cũ lên installation generation mới hơn. Nếu event không đủ dữ liệu để xác định generation, đưa vào trạng thái đối soát thay vì xóa credential mới một cách mù quáng.

Với `tokens_revoked`, so khớp thêm user ID và token type. Với `app_uninstalled`, áp dụng tombstone cho installation generation mà event đại diện; không để một callback cũ vô hiệu hóa lần cài đặt mới hơn.

## 13. Tích hợp với Bolt `InstallationService`

Bolt for Java cung cấp default handlers cho `tokens_revoked` và `app_uninstalled`, nhưng custom `InstallationService` phải xóa dữ liệu đúng phạm vi. Một số phương thức cần hỗ trợ:

```java
public interface InstallationCleanup {
    void deleteBot(Bot bot);
    void deleteInstaller(Installer installer);
    void deleteAll(String enterpriseId, String teamId);
}
```

Đây là đoạn minh họa các thao tác cleanup liên quan, không phải khai báo thay thế interface SDK. Hãy triển khai đầy đủ `InstallationService` theo phiên bản Slack Java SDK đang dùng.

Trong implementation thực tế:

- `deleteBot` chỉ xóa bot token record và cache tương ứng với installation/token identity.
- `deleteInstaller` chỉ xóa user token record của installer/user liên quan.
- `deleteAll` xóa hoặc vô hiệu hóa toàn bộ token/installation record cho enterprise/team đích.
- Mọi phương thức cần transaction và idempotent; gọi lại không làm hỏng trạng thái.
- Cleanup phải tăng generation hoặc ghi tombstone trước khi worker có thể tiếp tục claim job.
- Audit tombstone có thể được giữ lại ngay cả khi token record đã bị xóa.

Nếu dùng built-in handlers, hãy xác nhận các method deletion trong custom service có cập nhật cả database, cache và job state cần thiết. Nếu built-in handler chỉ xóa installation store, dùng một lớp cleanup riêng hoặc custom handler để hủy queue/scheduler.

## 14. Idempotency và event order không bảo đảm

Slack Events API có thể retry delivery. `event_id` là khóa phù hợp để deduplicate event. Không dựa vào thứ tự event đến để xây state machine.

Một bảng event inbox có thể lưu:

```sql
CREATE TABLE slack_revocation_event (
    event_id           VARCHAR(128) PRIMARY KEY,
    app_id             VARCHAR(64) NOT NULL,
    team_id            VARCHAR(64),
    event_type         VARCHAR(32) NOT NULL,
    event_time         BIGINT,
    installation_gen   BIGINT,
    processing_status  VARCHAR(24) NOT NULL,
    received_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    processed_at       TIMESTAMP WITH TIME ZONE
);
```

Quy tắc xử lý:

- Cùng `event_id` đến lần nữa: không chạy side effect lần hai.
- `tokens_revoked` đến trước: vô hiệu hóa đúng token records; nếu `app_uninstalled` đến sau thì dọn toàn installation.
- `app_uninstalled` đến trước: đặt tombstone uninstall; `tokens_revoked` đến sau không được tạo lại record hoặc đổi trạng thái về active.
- Event cũ đến sau reinstall: kiểm tra generation/time và không xóa token của installation mới.
- Event thiếu thông tin định danh: lưu để đối soát, không xóa rộng theo suy đoán.

## 15. Kiểm thử app uninstall và token revocation

Unit/integration test cần bao phủ cả token scope và queue behavior:

- `tokens_revoked` với `oauth` user ID chỉ vô hiệu hóa user token record tương ứng.
- `tokens_revoked` với `bot` user ID chỉ vô hiệu hóa bot token record tương ứng.
- Event không chứa token string; handler không tìm hoặc log token bằng cách parse payload giả định.
- `app_uninstalled` đánh dấu installation inactive và vô hiệu hóa toàn bộ token records thuộc đúng workspace/app.
- `tokens_revoked` và `app_uninstalled` có thể đến theo cả hai thứ tự mà kết quả cuối vẫn an toàn.
- Cùng `event_id` được giao lại không chạy cleanup hai lần.
- Event cũ đến sau reinstall không xóa installation generation mới.
- Worker đang chờ queue không claim job của installation đã uninstall.
- Worker đã claim job nhưng chưa gửi bị chặn bởi status/generation check.
- Request đang in-flight timeout chuyển sang `UNKNOWN` và không retry sau uninstall.
- Retry job, scheduled job và app-side notification job được hủy hoặc suppress.
- Incoming Webhook URL và token cache bị vô hiệu hóa; không còn worker nào dùng secret cũ.
- `missing_scope` không bị nhầm với `app_uninstalled`.
- `ratelimited` không làm token record bị xóa.
- Reinstall tạo generation mới và chỉ mở lại job được phép.
- Log/audit không chứa access token, refresh token, webhook URL hoặc client secret.

Có thể dùng mock Events API payload để kiểm thử handler, database test instance để kiểm tra transaction/generation và queue test để xác minh worker bị chặn. Với end-to-end test, dùng workspace thử nghiệm và thực hiện revoke/uninstall theo quy trình có thể khôi phục; không thử trên installation production.

## 16. Runbook khi app bị gỡ hoặc token bị thu hồi

1. Xác định `api_app_id`, `team_id`, event type và `event_id`.
2. Nếu là `tokens_revoked`, đọc user ID trong `tokens.oauth` và `tokens.bot`, xác định đúng token record.
3. Nếu là `app_uninstalled`, xác định installation generation cần đóng.
4. Deduplicate event và kiểm tra event có cũ hơn installation hiện tại không.
5. Chuyển trạng thái token/installation sang revoked hoặc uninstalled trong transaction.
6. Tăng generation, invalidate cache và xóa refresh lease liên quan.
7. Hủy job pending/retry/scheduled phía ứng dụng và chặn worker đang giữ generation cũ.
8. Đối soát request đang in-flight; giữ `UNKNOWN` nếu không biết Slack đã nhận message hay chưa.
9. Xác định có cần OAuth reauthorization/reinstall hay chỉ cần cấp lại một token.
10. Sau khi reinstall, tạo generation mới, lưu token pair mới và chỉ mở lại tác vụ hợp lệ.

Log nên có event ID, app/workspace alias, installation generation, token type, user ID, job ID và quyết định cleanup. Không log token value hoặc webhook URL.

## 17. Nguyên tắc cần ghi nhớ

`tokens_revoked` báo các token cụ thể bị thu hồi; `app_uninstalled` báo app đã bị gỡ hoàn toàn khỏi installation. Trong `tokens_revoked`, các mảng `oauth` và `bot` chứa user ID chứ không chứa token string. `auth.revoke` thu hồi một token; `apps.uninstall` gỡ app và thu hồi tất cả token của installation. Không nhầm các trường hợp này với `missing_scope`, rate limit hoặc lỗi mạng.

Với Java/Spring, bật Events API handlers phù hợp, dùng Bolt `enableTokenRevocationHandlers()` nếu custom `InstallationService` đã triển khai `deleteBot`, `deleteInstaller` và `deleteAll`. Khi uninstall, dừng queue, retry, scheduler và worker bằng trạng thái installation cùng generation fencing; không chỉ xóa token khỏi database. Xử lý event idempotent, không phụ thuộc thứ tự và giữ tombstone để event cũ không xóa nhầm lần reinstall mới. Những bước này giúp hệ thống ngừng gửi đúng lúc, bảo vệ workspace khác và tránh retry bằng credential đã bị thu hồi.

## Tài liệu tham khảo

- [Slack: `tokens_revoked` event](https://docs.slack.dev/reference/events/tokens_revoked/)
- [Slack: `app_uninstalled` event](https://docs.slack.dev/reference/events/app_uninstalled/)
- [Slack: `auth.revoke` method](https://docs.slack.dev/reference/methods/auth.revoke/)
- [Slack: `apps.uninstall` method](https://docs.slack.dev/reference/methods/apps.uninstall/)
- [Slack: Using token rotation — uninstalling apps](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack Java SDK: App Distribution (OAuth) — revocation handlers](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)
- [Slack: Events API](https://docs.slack.dev/apis/events-api/)
