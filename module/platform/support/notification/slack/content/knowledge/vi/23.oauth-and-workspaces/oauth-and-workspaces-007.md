# Đồng bộ thao tác làm mới token khi nhiều worker cùng sử dụng

Khi một Slack app được cài vào nhiều workspace hoặc một workspace có nhiều worker cùng xử lý notification, các worker có thể cùng đọc một access token sắp hết hạn. Nếu tất cả cùng gọi `oauth.v2.access` với một refresh token, chúng sẽ tranh nhau sử dụng cùng một credential. Slack refresh token được thiết kế để dùng một lần: request đầu tiên thành công sẽ cấp access token và refresh token mới; refresh token cũ sau đó bị thu hồi. Những worker còn lại có thể nhận lỗi, hoặc một worker ghi đè token mới bằng dữ liệu cũ nếu ứng dụng không kiểm soát việc lưu.

Giải pháp là phối hợp refresh theo từng installation và từng loại token. Tại một thời điểm chỉ một worker được quyền dùng refresh token hiện tại; worker còn lại chờ, đọc lại token pair mới từ kho dùng chung rồi tiếp tục. Việc lưu access token, refresh token và thời điểm hết hạn phải là một cập nhật nguyên tử. Với nhiều instance Java/Spring, khóa trong bộ nhớ một JVM là không đủ; cần cơ chế phối hợp phân tán hoặc khóa ở database.

## 1. Vì sao nhiều worker có thể làm hỏng vòng quay token?

Khi bật token rotation, access token Slack hết hạn sau 12 giờ. Ứng dụng dùng refresh token để gọi `oauth.v2.access`, nhận access token mới cùng refresh token kế tiếp. Refresh token cũ chỉ dùng một lần; không thể để các worker độc lập cùng dùng nó.

Ví dụ hai worker cùng đọc bản ghi installation:

```text
Kho token trước khi refresh:
  access_token  = A0
  refresh_token = R0
  expires_at    = 12:00

Worker A đọc A0/R0 ──┐
                    ├── cùng gọi oauth.v2.access(refresh_token=R0)
Worker B đọc A0/R0 ──┘

Slack chấp nhận một lần refresh:
  access_token  = A1
  refresh_token = R1

Worker còn lại dùng R0 đã được tiêu thụ và nhận lỗi.
```

Ngay cả khi chỉ một request refresh thành công, hệ thống vẫn có thể gặp lỗi ghi đè:

1. Worker A nhận `A1/R1` và lưu thành công.
2. Worker B có dữ liệu cũ `A0/R0` trong bộ nhớ.
3. Một luồng ghi cũ hoặc cache đồng bộ sai ghi lại `A0/R0`.
4. Những worker sau tiếp tục dùng refresh token cũ và refresh thất bại.

Vì vậy, cần ngăn cả hai loại race condition: nhiều worker gọi Slack bằng cùng refresh token và worker cũ ghi đè token pair mới.

## 2. Những quy tắc token rotation cần nhớ

Theo hướng dẫn Slack OAuth token rotation:

- Access token được xoay vòng hết hạn sau `expires_in` giây; với token rotation hiện hành, Slack trả `expires_in: 43200` (12 giờ).
- Refresh token là token dùng một lần. Mỗi lần refresh thành công phải lưu refresh token mới và dùng nó cho lần tiếp theo.
- `oauth.v2.access` cần `client_id`, `client_secret`, `grant_type=refresh_token` và refresh token hiện tại.
- Slack thu hồi refresh token đã dùng sau một khoảng grace period ngắn. Không dựa vào grace period để cho nhiều worker cùng refresh.
- Gọi refresh không lập tức vô hiệu hóa access token cũ; access token cũ vẫn có thể hoạt động đến thời điểm hết hạn.
- Slack áp dụng giới hạn tối đa hai access token đang hoạt động trong một số trường hợp refresh lặp trước khi hết hạn. Không refresh mỗi request hoặc để mỗi replica tự tạo một vòng quay riêng.
- Token rotation không thể tắt lại sau khi đã bật trong cấu hình app. Hãy thử nghiệm đầy đủ ở workspace phát triển trước khi bật production.

Không hard-code thời hạn 12 giờ vào logic nếu response có `expires_in`. Hãy lưu thời điểm hết hạn từ response và dùng một khoảng đệm cấu hình để refresh trước hạn. Điều này giúp hệ thống xử lý được thay đổi trong chính sách hoặc các loại token có đặc điểm riêng.

## 3. Khóa đúng phạm vi: installation và token subject

Không dùng một khóa toàn cục cho mọi workspace. Mỗi workspace installation có vòng đời token riêng. Ngoài ra, bot token và user token cũng là hai token pair độc lập.

Một khóa phối hợp có thể gồm:

```text
app_id
+ enterprise_id
+ team_id
+ token_type (BOT hoặc USER)
+ user_id (chỉ với user token)
```

Với bot token, khóa thường gắn với installation của workspace hoặc enterprise. Với user token, cần thêm user ID vì mỗi installer/user có thể có token pair riêng. Chuẩn hóa cách biểu diễn các giá trị `null` của `enterprise_id` hoặc `team_id` để khóa database/Redis không vô tình gộp hai installation.

| Token | Dữ liệu nhận diện | Khóa refresh gợi ý |
|---|---|---|
| Bot token | App + enterprise/workspace installation | `appId:enterpriseId:teamId:BOT` |
| User token | App + enterprise/workspace + user | `appId:enterpriseId:teamId:USER:userId` |
| App-level token có rotation | App + token record/name hoặc định danh token | Một khóa riêng cho từng app-level token record |

Không dùng cùng refresh lock cho bot token và user token. Không dùng cùng token pair giữa các workspace. Nếu một installation có cả bot và user token, mỗi pair cần được refresh và lưu riêng.

## 4. Lưu token pair trong kho dùng chung

Khi ứng dụng chạy nhiều replica, mọi worker cần đọc cùng một nguồn dữ liệu bền vững. Có thể dùng PostgreSQL/MySQL, Redis kết hợp database hoặc một installation store được chia sẻ. Không lưu refresh token chỉ trong biến static, local file hoặc cache riêng của từng container.

Ví dụ schema quan hệ:

```sql
CREATE TABLE slack_installation_token (
    token_record_id       VARCHAR(128) PRIMARY KEY,
    app_id                VARCHAR(64) NOT NULL,
    enterprise_id         VARCHAR(64),
    team_id               VARCHAR(64),
    token_type            VARCHAR(16) NOT NULL,
    user_id               VARCHAR(64),
    access_token_cipher   TEXT NOT NULL,
    refresh_token_cipher  TEXT NOT NULL,
    expires_at            TIMESTAMP WITH TIME ZONE NOT NULL,
    token_version         BIGINT NOT NULL,
    refresh_state         VARCHAR(24) NOT NULL,
    lease_owner           VARCHAR(128),
    lease_until           TIMESTAMP WITH TIME ZONE,
    refresh_generation    BIGINT NOT NULL DEFAULT 0,
    updated_at            TIMESTAMP WITH TIME ZONE NOT NULL
);
```

Đây là schema minh họa; cần tạo unique constraint phù hợp với installation key thực tế. Các trường `access_token_cipher` và `refresh_token_cipher` phải chứa ciphertext từ lớp mã hóa ứng dụng/KMS, không phải token plaintext. `token_version` hỗ trợ optimistic concurrency; `lease_owner`, `lease_until` và `refresh_generation` hỗ trợ điều phối refresh.

Lưu access token, refresh token và `expires_at` trong cùng một transaction. Không cập nhật access token trước rồi mới cập nhật refresh token bằng một transaction khác. Nếu tiến trình chết giữa hai lần ghi, hệ thống có thể lưu access token mới nhưng mất refresh token mới, khiến lần refresh sau không thể tiếp tục.

## 5. Quy trình single-flight: một worker refresh, các worker khác chờ

Single-flight nghĩa là chỉ một thao tác refresh đang diễn ra cho cùng một token pair. Các request khác không gọi Slack với refresh token cũ; chúng chờ kết quả hoặc đọc lại bản ghi sau khi worker thắng hoàn tất.

Quy trình tổng quát:

1. Worker đọc token record mới nhất.
2. Nếu `expires_at` còn xa hơn ngưỡng refresh, dùng access token hiện tại.
3. Nếu token sắp hết hạn, worker thử lấy lease/khóa cho đúng token record.
4. Nếu không lấy được khóa, worker chờ ngắn hoặc đọc lại kho dữ liệu; không gọi refresh.
5. Worker lấy được khóa đọc lại record sau khi khóa được cấp, vì token có thể đã được worker khác cập nhật ngay trước đó.
6. Nếu record mới đã có access token còn hạn, nhả khóa và dùng token mới.
7. Nếu vẫn cần refresh, gọi Slack bằng refresh token mới nhất trong record.
8. Khi thành công, lưu access token mới, refresh token mới và `expires_at` trong một transaction có kiểm tra version/generation.
9. Nhả lease sau khi transaction hoàn tất.
10. Worker đang chờ đọc lại record và dùng access token mới.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as Shared token store
    participant Slack as Slack OAuth API
    A->>DB: Read token record version 7
    B->>DB: Read token record version 7
    A->>DB: Acquire refresh lease
    DB-->>A: Lease granted, generation 12
    B->>DB: Acquire refresh lease
    DB-->>B: Lease busy
    B->>DB: Wait / re-read later
    A->>DB: Re-read current refresh token
    A->>Slack: oauth.v2.access(refresh_token=R7)
    Slack-->>A: A8, R8, expires_in
    A->>DB: Atomic save A8/R8/expiry, version 8
    A->>DB: Release lease
    B->>DB: Re-read token record
    DB-->>B: A8/R8, version 8
    B->>B: Use A8; do not refresh R7
```

Điểm quan trọng là worker B phải đọc lại token sau khi không lấy được khóa. Không giữ bản sao `R7` đã đọc trước đó rồi gọi refresh sau khi worker A hoàn tất.

## 6. Dùng lease và fencing/version để tránh stale writer

Một distributed lock cần xử lý trường hợp worker bị treo hoặc mất kết nối khi đang giữ khóa. Lease có thời hạn cho phép worker khác tiếp quản nếu chủ sở hữu đã chết. Tuy nhiên, nếu lease hết hạn trong lúc request OAuth của worker cũ vẫn đang chạy, worker mới có thể bắt đầu refresh cùng refresh token. Do Slack không nhận fencing token từ ứng dụng, lease phải được gia hạn khi cần và có thời hạn dài hơn timeout tối đa của request OAuth cộng khoảng đệm.

Có thể dùng hai cơ chế bổ trợ:

- **Lease owner + lease expiry:** chỉ worker giữ lease hiện tại mới được phép bắt đầu refresh.
- **Fencing generation hoặc token version:** mỗi lần cấp lease tăng generation; khi lưu kết quả, database chỉ chấp nhận generation/version mà worker đang sở hữu. Worker cũ không thể ghi đè token pair mới hơn.

Ví dụ SQL ý tưởng để claim lease:

```sql
UPDATE slack_installation_token
SET lease_owner = :workerId,
    lease_until = :leaseUntil,
    refresh_generation = refresh_generation + 1,
    refresh_state = 'REFRESHING'
WHERE token_record_id = :recordId
  AND expires_at <= :refreshThreshold
  AND (lease_until IS NULL OR lease_until < :now);
```

Nếu số dòng cập nhật là `1`, worker đã claim được lease. Nếu là `0`, worker khác đang giữ lease hoặc token chưa cần refresh. Đọc lại bản ghi để phân biệt hai trường hợp.

Khi lưu kết quả, kiểm tra generation và version:

```sql
UPDATE slack_installation_token
SET access_token_cipher = :newAccessCipher,
    refresh_token_cipher = :newRefreshCipher,
    expires_at = :newExpiresAt,
    token_version = token_version + 1,
    refresh_state = 'READY',
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE token_record_id = :recordId
  AND lease_owner = :workerId
  AND refresh_generation = :generation
  AND token_version = :versionBeforeRefresh;
```

Nếu update không tác động dòng nào, worker không còn quyền ghi kết quả. Không được ghi đè bằng một câu `save()` không có điều kiện. Hãy đọc lại record hiện tại và xử lý kết quả theo version mới.

Fencing/version bảo vệ kho lưu trữ khỏi stale writer; nó không ngăn Slack nhận hai request refresh đang đồng thời bay trên mạng. Vì vậy, vẫn cần giữ lease ổn định trong toàn bộ request OAuth, gia hạn lease nếu thời gian xử lý kéo dài và đặt HTTP timeout nhỏ hơn lease window.

## 7. Xử lý worker không lấy được lease

Worker thua cuộc không nên giữ thread trong một vòng lặp polling dày. Có thể dùng:

- Chờ bằng notification/event từ distributed lock service nếu hạ tầng hỗ trợ.
- Poll database/Redis theo khoảng tăng dần ngắn, có jitter và giới hạn tổng thời gian.
- Đưa request nghiệp vụ vào queue chờ token provider sẵn sàng.
- Đọc lại token record trước mỗi lần dùng, có kiểm tra `token_version` để loại bỏ cache cũ.

Nếu access token cũ vẫn còn hạn, worker có thể tiếp tục dùng nó trong lúc worker khác refresh, vì Slack không lập tức vô hiệu hóa access token cũ khi refresh thành công. Tuy nhiên, không dùng refresh token cũ để tự refresh lần nữa. Nếu access token đã hết hạn và worker khác chưa lưu token mới, chờ trong giới hạn hợp lý rồi chuyển lỗi sang trạng thái cần phục hồi.

Không tạo một refresh lock cho toàn bộ ứng dụng. Khóa quá rộng sẽ khiến workspace độc lập chờ nhau và giảm khả năng phục vụ. Mỗi token record cần có khóa riêng.

## 8. Gọi `oauth.v2.access` và lưu cặp token mới

Request refresh sử dụng OAuth v2:

```http
POST https://slack.com/api/oauth.v2.access
Content-Type: application/x-www-form-urlencoded

client_id=YOUR_CLIENT_ID
client_secret=YOUR_CLIENT_SECRET
grant_type=refresh_token
refresh_token=CURRENT_REFRESH_TOKEN
```

Response thành công chứa access token, refresh token mới và thời hạn:

```json
{
  "ok": true,
  "access_token": "xoxe.xoxb-...",
  "token_type": "bot",
  "expires_in": 43200,
  "refresh_token": "xoxe-...",
  "scope": "chat:write,channels:read",
  "team": {
    "id": "T0123456789"
  }
}
```

Ví dụ Java dùng Slack API Client (tên model/getter cần đối chiếu phiên bản SDK đang pin):

```java
OAuthV2AccessResponse response = methods.oauthV2Access(req -> req
    .clientId(clientId)
    .clientSecret(clientSecret)
    .grantType("refresh_token")
    .refreshToken(currentRefreshToken));

if (!response.isOk()) {
    throw new SlackTokenRefreshException(response.getError());
}

Instant newExpiresAt = clock.instant().plusSeconds(response.getExpiresIn());

tokenRepository.replaceTokenPairAtomically(
    tokenRecordId,
    expectedVersion,
    expectedGeneration,
    encrypt(response.getAccessToken()),
    encrypt(response.getRefreshToken()),
    newExpiresAt
);
```

`replaceTokenPairAtomically` là phương thức repository do ứng dụng định nghĩa. Nó phải kiểm tra version/generation và cập nhật cả hai token cùng `expires_at` trong một transaction. Không log `currentRefreshToken`, response object đầy đủ hoặc hai token mới.

## 9. Dùng Bolt for Java và `InstallationService`

Nếu ứng dụng dùng Bolt for Java với OAuth installation store, SDK có hỗ trợ token rotation. Tài liệu Java SDK yêu cầu `InstallationService` tương thích với token rotation và các trường mới phải được lưu/đọc đúng.

Theo release notes Bolt Java v1.9.0, custom `InstallationService` cần:

- Triển khai `saveBot(Bot bot)`.
- Cập nhật `findBot`/`saveBot` để lưu và trả `botRefreshToken`, `botTokenExpiresAt`.
- Cập nhật dữ liệu `Installer` để lưu và trả `installerUserRefreshToken`, `installerUserTokenExpiresAt`.
- Nếu lưu cả bot và installer, cập nhật các phương thức lưu tương ứng để bảo toàn token pair mới.

Bolt authorization middleware sử dụng `TokenRotator` để kiểm tra token sắp hết hạn; nếu cần refresh, middleware cập nhật access token, refresh token, expiry trong model rồi gọi `InstallationService` để lưu. Với nhiều workspace, dùng `InstallationService` có khóa và storage theo installation thay vì một bot token toàn cục.

### Điều Bolt không tự giải quyết cho mọi deployment

Bolt tự động hóa luồng refresh ở cấp framework khi được cấu hình đúng, nhưng custom `InstallationService` vẫn là nơi quyết định cách dữ liệu được lưu. Không mặc định rằng một `saveBot()` thông thường đã an toàn trước nhiều replica cùng đọc và refresh một record. Hãy bảo đảm store có atomic update, version check và phối hợp phân tán theo installation.

Đặc biệt, source của middleware có thể đọc installation, gọi `TokenRotator.performTokenRotation(...)` rồi lưu `saveBot(...)`/`saveInstallerAndBot(...)`. Nếu các replica cùng đọc một refresh token trước khi bất kỳ replica nào lưu kết quả, store cần cơ chế single-flight bên dưới để chỉ một replica gọi refresh. Chỉ thêm `synchronized` trong một instance không bảo vệ được các instance khác.

Ví dụ cấu trúc custom service (mang tính minh họa):

```java
public final class SharedInstallationService implements InstallationService {
    private final InstallationRepository repository;
    private final DistributedRefreshCoordinator refreshCoordinator;

    @Override
    public Bot findBot(String enterpriseId, String teamId) {
        return repository.findBot(enterpriseId, teamId);
    }

    @Override
    public void saveBot(Bot bot) {
        repository.saveBotWithVersionCheck(bot);
    }

    // Các phương thức InstallationService còn lại được triển khai
    // theo schema, authorization và lịch sử installation của ứng dụng.
}
```

Đoạn code chỉ minh họa trách nhiệm của store; `InstallationService` có nhiều method khác phải triển khai theo đúng interface SDK đang dùng. Cần tích hợp `DistributedRefreshCoordinator` vào điểm thực sự thực hiện refresh hoặc lớp authorization/service tương ứng. Không coi ví dụ rút gọn này là một implementation hoàn chỉnh có thể compile ngay.

Nếu dùng Bolt, bật xử lý event `tokens_revoked` và `app_uninstalled` để xóa hoặc vô hiệu hóa installation record tương ứng. Điều này giúp store không tiếp tục cung cấp token đã bị thu hồi hoặc installation đã gỡ.

## 10. Cách xử lý lỗi khi refresh

Không phải lỗi refresh nào cũng có thể retry bằng refresh token hiện tại.

| Tình huống | Cách xử lý |
|---|---|
| Worker không lấy được lease | Đọc lại token store; nếu token đã mới thì dùng token mới, nếu worker khác đang refresh thì chờ |
| Slack trả thành công | Lưu access token + refresh token + expiry nguyên tử rồi nhả lease |
| Slack trả lỗi xác thực refresh token | Đọc lại store trước; có thể worker khác đã xoay token. Nếu store vẫn giữ refresh token cũ và không có refresh đang chạy, đánh dấu cần reauthorization/điều tra |
| HTTP 429 | Tôn trọng `Retry-After`; giữ lease hoặc trạng thái phối hợp theo chính sách để không worker khác gọi cùng token ngay lập tức |
| HTTP 5xx trước khi Slack xử lý | Retry có giới hạn nếu biết request chưa được xử lý; giữ single-flight |
| Timeout sau khi gửi request | Kết quả chưa xác định; không lập tức dùng lại refresh token cũ từ mọi worker |
| Database lỗi sau khi Slack đã cấp token mới | Đánh dấu `REFRESH_UNKNOWN`; ưu tiên phục hồi kết quả mới từ worker/secret store an toàn nếu còn, không ghi đè bằng token cũ |
| `invalid_grant` hoặc refresh token bị thu hồi | Kiểm tra bản ghi mới hơn và trạng thái installation; nếu không có token pair mới hợp lệ, yêu cầu OAuth reauthorization/reinstall theo quy trình |

### Trạng thái `REFRESH_UNKNOWN`

Một trường hợp khó là Slack đã tiêu thụ refresh token và trả cặp token mới, nhưng worker chết trước khi lưu response. Database vẫn giữ refresh token cũ, còn Slack có thể đã vô hiệu hóa nó. Worker khác dùng token cũ sẽ nhận lỗi.

Không có cách an toàn để suy ra refresh token mới từ access token cũ hoặc tự tái tạo chuỗi token. Vì refresh token là secret chỉ được trả về trong response, ứng dụng phải cố gắng giữ response trong bộ nhớ an toàn và commit ngay. Nếu kết quả đã mất hoàn toàn, có thể cần yêu cầu cài đặt/ủy quyền lại để nhận token pair mới. Đừng tự động retry vô hạn hoặc hạ cấp sang token cũ.

Với request timeout, Slack có thể đã nhận và xử lý request dù client không nhận response. Hãy đánh dấu trạng thái chưa xác định, kiểm tra worker/transaction/log an toàn và chờ kết quả điều phối. Không dùng grace period của Slack như bảo đảm rằng gọi lại refresh token cũ sẽ an toàn.

## 11. Cập nhật cache và client sau khi refresh

Nhiều ứng dụng cache token trong memory để giảm truy vấn database. Sau khi một worker refresh thành công, các instance khác cần ngừng dùng refresh token cũ. Một số cách:

- Cache token theo `token_record_id` kèm `token_version`.
- Phát event invalidation sau khi commit transaction; event chỉ là tín hiệu, database vẫn là nguồn dữ liệu chuẩn.
- Khi cache miss hoặc version cũ, đọc lại token pair mới nhất.
- Không cache refresh token lâu hơn version hiện tại; không ghi cache trước khi transaction database commit.
- Với API request đang chạy bằng access token cũ, cho phép hoàn tất nếu Slack vẫn chấp nhận token; với lần refresh tiếp theo, luôn đọc refresh token mới.

Không broadcast token plaintext qua message queue hoặc log. Nếu event invalidation chỉ cần chứa installation key và version mới thì không cần gửi token trong event.

## 12. Lịch refresh chủ động và khoảng đệm hết hạn

Không đợi access token hết hạn mới refresh. Hãy lên lịch trước `expires_at` với một khoảng đệm đủ cho:

- Sai lệch đồng hồ giữa các instance.
- Thời gian chờ lock/lease.
- Timeout và retry mạng.
- Tải của OAuth API và thời gian commit database.
- Độ trễ của queue hoặc scheduler.

Có thể cấu hình refresh window, ví dụ một khoảng thời gian trước hạn, nhưng không cần refresh quá sớm hoặc lặp lại mỗi request. Dùng `expires_in` từ response để tính `expires_at`, và chỉ refresh khi token sắp hết hạn theo policy. Một scheduled job chỉ nên tạo tín hiệu “token này cần kiểm tra”; chính coordinator vẫn phải kiểm tra lại expiry và lấy lease trước khi gọi Slack.

Ví dụ điều kiện:

```java
boolean shouldRefresh(Instant expiresAt, Instant now, Duration safetyWindow) {
    return !expiresAt.isAfter(now.plus(safetyWindow));
}
```

Đặt safety window dựa trên SLA và latency thực tế của hệ thống. Nếu worker khởi động lại và chạy lại scheduled job, lease/single-flight vẫn phải bảo vệ token record khỏi refresh đồng thời.

## 13. Cô lập nhiều workspace và nhiều ứng dụng

Với app được cài ở nhiều workspace, không lưu token bằng một biến `SLACK_BOT_TOKEN` toàn cục. OAuth installation store cần phân biệt app, enterprise, team và user khi cần. Mỗi installation có token pair và expiry riêng.

Ví dụ:

| Installation | Token record | Refresh độc lập? |
|---|---|---|
| App A / Team T1 / Bot | `A:T1:BOT` | Có |
| App A / Team T2 / Bot | `A:T2:BOT` | Có |
| App A / Team T1 / User U1 | `A:T1:USER:U1` | Có |
| App A / Team T1 / User U2 | `A:T1:USER:U2` | Có |
| App B / Team T1 / Bot | `B:T1:BOT` | Có |

Khóa theo đúng installation giúp worker của Team T1 không chặn Team T2, và refresh bot token không chặn user token. Khi xóa app hoặc thu hồi token, cập nhật đúng record và cache tương ứng; không xóa credential của workspace khác.

## 14. Bảo vệ token trong toàn bộ quy trình

Refresh token thường có thời gian sử dụng dài hơn access token và có thể tạo ra các token kế tiếp. Coi nó là secret có mức nhạy cảm cao:

- Mã hóa access token, refresh token và client secret khi lưu.
- Giới hạn quyền đọc/ghi token store theo service account và môi trường.
- Không log request form, `Authorization` header, response JSON đầy đủ hoặc token exception.
- Không đưa token vào metric label, trace span hoặc audit message.
- Không gửi token plaintext qua Redis Pub/Sub, queue hoặc event bus.
- Dùng TLS cho database/Redis và OAuth endpoint.
- Có audit record về thời điểm refresh, installation key, token version và kết quả; không ghi giá trị token.
- Xóa hoặc vô hiệu hóa token record khi nhận `tokens_revoked`/`app_uninstalled` hoặc khi installation bị gỡ.
- Tách client secret khỏi bot/user token và chỉ cấp cho thành phần cần gọi OAuth refresh.

Nếu phát hiện token bị lộ, thu hồi/rotate theo quy trình Slack và điều tra các lần refresh gần nhất. Không chỉ xóa token khỏi log rồi tiếp tục dùng credential đã lộ.

## 15. Kiểm thử đồng bộ nhiều worker

Unit test một worker không đủ để chứng minh thiết kế an toàn. Cần mô phỏng nhiều worker cùng đọc một token record và cùng đến hạn refresh.

Các trường hợp cần kiểm tra:

- Hai hoặc nhiều worker đồng thời phát hiện cùng token sắp hết hạn; chỉ một worker gọi `oauth.v2.access`.
- Worker thua lease đọc lại token pair mới và không sử dụng refresh token cũ.
- Hai workspace khác nhau có thể refresh song song mà không chặn nhau.
- Bot token và user token của cùng workspace có khóa riêng.
- Token pair mới và `expires_at` được lưu trong cùng transaction.
- Worker cũ không thể ghi đè record có `token_version` hoặc fencing generation mới hơn.
- Lease được gia hạn khi request OAuth còn chạy; lease không hết hạn giữa chừng và mở cửa cho request refresh thứ hai.
- Worker chết trước khi gọi Slack giải phóng lease sau timeout.
- Worker chết sau khi Slack thành công nhưng trước khi commit tạo trạng thái `REFRESH_UNKNOWN`, không retry mù quáng refresh token cũ.
- `invalid_grant` từ worker thua cuộc khiến nó đọc lại store trước khi yêu cầu reauthorization.
- Access token cũ còn hiệu lực trong thời gian Slack cho phép không bị nhầm với refresh token cũ.
- Cache ở các instance được invalidation theo version sau khi commit.
- Secret không xuất hiện trong log, trace, metric hoặc test report.

Ví dụ test concurrency ở mức khái niệm:

```java
@Test
void onlyOneWorkerRefreshesTheSameTokenRecord() throws Exception {
    // Arrange: cùng một installation record có access A0, refresh R0 sắp hết hạn.
    // Khởi chạy nhiều worker đồng thời với cùng tokenRecordId.
    // Mock OAuth endpoint đếm số lần refresh và trả A1/R1.

    // Assert:
    // - OAuth refresh được gọi đúng một lần.
    // - Database chỉ lưu một cặp token mới A1/R1.
    // - Mọi worker kết thúc bằng việc dùng version mới hoặc chờ có giới hạn.
    // - Không worker nào ghi lại A0/R0.
}
```

Trong integration test, dùng database/Redis test instance thật để kiểm tra atomic update và lease. Mock OAuth response chỉ kiểm tra logic ứng dụng; nó không chứng minh Slack refresh token có thể dùng nhiều lần. Không sử dụng refresh token production trong test.

## 16. Runbook khi nhiều worker báo lỗi refresh

Khi có lỗi `invalid_grant`, `invalid_auth` hoặc nhiều worker cùng báo token hết hạn:

1. Xác định app, enterprise/workspace, token type và user ID liên quan.
2. Đọc token record hiện tại, `token_version`, `expires_at`, `refresh_state` và lease metadata; không hiển thị token plaintext.
3. Kiểm tra có worker khác vừa refresh và commit version mới hay không.
4. Nếu version đã tăng, invalidate cache cũ và dùng token pair mới.
5. Nếu lease đang được giữ, không khởi tạo một refresh song song; chờ worker sở hữu lease.
6. Nếu lease hết hạn, kiểm tra worker cũ có thể còn request OAuth đang chạy hay không trước khi cấp lease mới.
7. Nếu Slack có thể đã tiêu thụ refresh token nhưng database chưa có token pair mới, đánh dấu `REFRESH_UNKNOWN` và ngăn retry mù quáng.
8. Nếu refresh token thực sự bị thu hồi hoặc không thể khôi phục token mới, thực hiện OAuth reauthorization/reinstall theo quy trình.
9. Sau khi khôi phục, kiểm tra nhiều worker cùng dùng token version mới và theo dõi lỗi refresh trong ít nhất một chu kỳ.

Log vận hành nên ghi `token_record_id` nội bộ, installation alias, token type, version, generation, worker ID, thời gian giữ lease và mã lỗi Slack. Không ghi access token, refresh token hoặc client secret.

## 17. Nguyên tắc cần ghi nhớ

Refresh token Slack là token dùng một lần; khi nhiều worker cùng dùng một token pair, chỉ một worker được phép thực hiện refresh. Hãy khóa theo app/installation/token type/user, đọc lại record sau khi lấy lease, lưu access token + refresh token + expiry nguyên tử và dùng version/fencing để ngăn stale writer. Với nhiều instance, `synchronized` hoặc `ConcurrentHashMap` trong một JVM không đủ.

Bolt for Java có hỗ trợ token rotation nếu `InstallationService` lưu các trường refresh token và expiry đúng cách, nhưng storage tùy chỉnh vẫn phải bảo đảm đồng bộ phân tán. Nếu request refresh timeout sau khi có thể đã tới Slack, xử lý như `REFRESH_UNKNOWN`; không phát lại refresh token cũ một cách mù quáng. Bảo vệ token store, kiểm thử concurrency và có runbook reauthorization giúp ứng dụng Java/Spring duy trì kết nối Slack ổn định qua nhiều workspace và nhiều worker.

## Tài liệu tham khảo

- [Slack: Using token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack: Tokens](https://docs.slack.dev/authentication/tokens/)
- [Slack Java SDK: App Distribution (OAuth)](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)
- [Slack Java SDK: Bolt for Java v1.9.0 release notes](https://github.com/slackapi/java-slack-sdk/releases/tag/v1.9.0)
- [Slack Java SDK: MultiTeamsAuthorization token rotation middleware (v1.9.0)](https://github.com/slackapi/java-slack-sdk/blob/v1.9.0/bolt/src/main/java/com/slack/api/bolt/middleware/builtin/MultiTeamsAuthorization.java)
