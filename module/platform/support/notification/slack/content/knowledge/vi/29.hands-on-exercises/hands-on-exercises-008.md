# Định tuyến nhiều workspace mà tách biệt token, dữ liệu và hạn mức

## 1. Mục tiêu bài thực hành

Trong bài thực hành này, bạn xây dựng một Slack notification service cho nhiều khách hàng. Mỗi khách hàng có thể kết nối một hoặc nhiều Slack workspace vào cùng một Slack app. Service phải chọn đúng installation, lấy đúng credential, chỉ truy cập dữ liệu của tenant hiện tại và phối hợp rate limit giữa mọi worker.

Bài tập thuộc module SUPPORT_NOTIFICATION_SLACK, sử dụng Java/Spring, Slack Web API, Incoming Webhooks, Slack SDK và Block Kit. Trọng tâm là ba ranh giới cần được bảo vệ độc lập:

1. **Credential isolation:** token và webhook của workspace A không được dùng khi gửi tới workspace B.
2. **Data isolation:** notification, destination, delivery attempt và audit của tenant A không được truy cập bằng context của tenant B.
3. **Quota isolation:** worker ở các replica phải chia sẻ trạng thái rate limit theo đúng phạm vi Slack áp dụng, đồng thời không để một workspace bị giới hạn làm nghẽn tất cả workspace khác.

Kết quả mong đợi là một service có thể xử lý notification cho ít nhất ba workspace thử nghiệm, chạy nhiều worker đồng thời, chịu được token rotation và HTTP 429, đồng thời có test chứng minh không rò rỉ credential hoặc dữ liệu giữa các tenant.

## 2. Kịch bản và yêu cầu nghiệp vụ

Một nền tảng hỗ trợ khách hàng có ba tenant:

| Tenant nội bộ | Slack workspace | Kênh nhận | Yêu cầu |
| --- | --- | --- | --- |
| tenant-north | Workspace North | #support-alerts | Cảnh báo ticket mức critical và thông báo kết quả job. |
| tenant-central | Workspace Central | #ops-notifications | Cảnh báo vận hành và cập nhật trạng thái xử lý. |
| tenant-south | Workspace South | #support-alerts | Cảnh báo ticket và báo cáo định kỳ. |

Cả ba workspace cài cùng một Slack app, nhưng mỗi installation có bot identity và bot token riêng. Tên channel có thể giống nhau giữa workspace; channel ID thì khác nhau. Hệ thống không được định tuyến chỉ dựa vào tên channel.

Các luồng nghiệp vụ:

- API nội bộ nhận notification kèm tenant context và recipient key.
- Destination resolver tìm installation và channel thuộc tenant đó.
- Credential resolver lấy bot token hoặc webhook secret của đúng installation.
- Sender chọn Web API hoặc Incoming Webhook theo cấu hình destination.
- Shared rate limiter phối hợp quota giữa các worker.
- Delivery tracker lưu trạng thái, attempt và kết quả theo tenant.
- Nếu Slack trả HTTP 429, mọi worker liên quan phải tôn trọng Retry-After theo phạm vi limiter đã xác định.
- Nếu token bị revoke hoặc thiếu scope, chỉ installation bị ảnh hưởng chuyển sang trạng thái cần re-authorization.

Không cho client gửi trực tiếp bot token, webhook URL, Slack channel ID hoặc installation ID để chọn credential. Client chỉ gửi recipient key được hệ thống công bố; backend tự resolve tenant và installation từ danh tính caller đã xác thực.

## 3. Sơ đồ kiến trúc mục tiêu

~~~mermaid
flowchart TD
    Caller[Internal caller] --> Auth[Tenant authentication]
    Auth --> API[Notification API]
    API --> DB[(Shared database)]
    DB --> W1[Worker A]
    DB --> W2[Worker B]
    W1 --> Resolver[Installation and destination resolver]
    W2 --> Resolver
    Resolver --> Vault[(Encrypted credential store)]
    W1 --> Limiter[(Shared rate limiter)]
    W2 --> Limiter
    W1 --> SlackA[Slack workspace North]
    W2 --> SlackB[Slack workspace Central]
    W1 --> SlackC[Slack workspace South]
    API --> Obs[Metrics logs traces]
    W1 --> Obs
    W2 --> Obs
~~~

Database lưu metadata và trạng thái nghiệp vụ. Secret manager hoặc kho credential mã hóa giữ token. Redis có thể giữ rate-limit buckets và cooldown dùng chung. Cache local chỉ là bản sao có TTL/version; nó không phải nguồn chân lý cho tenant mapping, token status hoặc quota.

## 4. Chuẩn bị môi trường thử nghiệm

Tạo hoặc sử dụng ba Slack workspace test do bạn có quyền quản trị. Không dùng credential production trong bài tập.

Trong mỗi workspace:

1. Cài cùng một Slack app.
2. Tạo hoặc chọn một channel thử nghiệm.
3. Mời bot vào channel nếu Web API method yêu cầu membership.
4. Ghi nhận team ID, channel ID và bot user ID từ dữ liệu installation/API phù hợp.
5. Cấp bot scopes tối thiểu cho chức năng gửi message.
6. Nếu thử Incoming Webhooks, bật capability và cấp webhook riêng cho từng installation.
7. Lưu credential trong secret manager test hoặc secret store giả lập; không ghi token vào file seed hay log.

Cấu hình ứng dụng dùng một app ID nhưng có nhiều installation. Nếu bài tập được chạy với các app test riêng biệt, vẫn phải giữ khóa app ID trong installation record để resolver không thể chọn nhầm app.

## 5. Thiết kế dữ liệu đa tenant

Tạo các bảng tối thiểu:

- tenant: khách hàng nội bộ.
- slack_installation: quan hệ giữa tenant và Slack app/workspace.
- slack_destination: recipient key ánh xạ tới channel hoặc webhook của installation.
- slack_notification: yêu cầu gửi.
- slack_delivery_attempt: từng lần dispatch.
- slack_credential_metadata: secret reference, version, type và trạng thái; giá trị bí mật nằm trong secret manager hoặc ciphertext.
- slack_audit_event: thay đổi quyền, installation, destination và delivery quan trọng.

Ví dụ schema rút gọn PostgreSQL:

~~~sql
CREATE TABLE tenant (
    id              UUID PRIMARY KEY,
    tenant_key      VARCHAR(80) NOT NULL UNIQUE,
    status          VARCHAR(24) NOT NULL
);

CREATE TABLE slack_installation (
    id              UUID PRIMARY KEY,
    tenant_id       UUID NOT NULL REFERENCES tenant(id),
    app_id          VARCHAR(40) NOT NULL,
    team_id         VARCHAR(40),
    enterprise_id   VARCHAR(40),
    bot_user_id     VARCHAR(40),
    status          VARCHAR(24) NOT NULL,
    granted_scopes  TEXT[] NOT NULL DEFAULT '{}',
    UNIQUE (tenant_id, app_id, team_id),
    UNIQUE (tenant_id, id)
);

CREATE TABLE slack_credential_metadata (
    id                  UUID PRIMARY KEY,
    tenant_id           UUID NOT NULL REFERENCES tenant(id),
    installation_id     UUID NOT NULL,
    credential_type     VARCHAR(32) NOT NULL,
    secret_ref          VARCHAR(240) NOT NULL,
    credential_version  BIGINT NOT NULL,
    status              VARCHAR(24) NOT NULL,
    expires_at          TIMESTAMPTZ,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, installation_id, credential_type, credential_version),
    FOREIGN KEY (tenant_id, installation_id)
        REFERENCES slack_installation(tenant_id, id)
);

CREATE TABLE slack_destination (
    id                  UUID PRIMARY KEY,
    tenant_id           UUID NOT NULL REFERENCES tenant(id),
    installation_id     UUID NOT NULL REFERENCES slack_installation(id),
    destination_key     VARCHAR(100) NOT NULL,
    channel_id          VARCHAR(40),
    transport           VARCHAR(24) NOT NULL,
    webhook_secret_ref  VARCHAR(240),
    status              VARCHAR(24) NOT NULL,
    UNIQUE (tenant_id, destination_key),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, id, installation_id),
    FOREIGN KEY (tenant_id, installation_id)
        REFERENCES slack_installation(tenant_id, id)
);

CREATE TABLE slack_notification (
    id                  UUID PRIMARY KEY,
    tenant_id           UUID NOT NULL REFERENCES tenant(id),
    destination_id      UUID NOT NULL,
    idempotency_key     VARCHAR(160) NOT NULL,
    payload_ref         VARCHAR(240) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    available_at        TIMESTAMPTZ NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, id, destination_id),
    FOREIGN KEY (tenant_id, destination_id)
        REFERENCES slack_destination(tenant_id, id)
);

CREATE TABLE slack_delivery_attempt (
    id                  UUID PRIMARY KEY,
    tenant_id           UUID NOT NULL,
    notification_id     UUID NOT NULL,
    attempt_number      INTEGER NOT NULL,
    destination_id      UUID NOT NULL,
    installation_id     UUID NOT NULL,
    transport           VARCHAR(24) NOT NULL,
    outcome             VARCHAR(32) NOT NULL,
    slack_error_code    VARCHAR(80),
    started_at          TIMESTAMPTZ NOT NULL,
    completed_at        TIMESTAMPTZ,
    FOREIGN KEY (tenant_id, notification_id, destination_id)
        REFERENCES slack_notification(tenant_id, id, destination_id),
    FOREIGN KEY (tenant_id, destination_id, installation_id)
        REFERENCES slack_destination(tenant_id, id, installation_id),
    UNIQUE (tenant_id, notification_id, attempt_number)
);
~~~

Schema là điểm khởi đầu cho PostgreSQL. Có thể bổ sung composite foreign key cho installation/destination, index theo trạng thái và available_at, retention, encryption hoặc partitioning. Điểm quan trọng là mọi quan hệ tenant-sensitive phải mang tenant_id và được ràng buộc bằng khóa phù hợp; không chỉ dựa vào việc developer nhớ thêm điều kiện WHERE.

## 6. Ràng buộc tenant ở mọi truy vấn

Một lỗi phổ biến là truy vấn destination bằng ID mà không kèm tenant:

~~~sql
SELECT *
FROM slack_destination
WHERE id = :destination_id;
~~~

Thay bằng truy vấn có tenant context:

~~~sql
SELECT *
FROM slack_destination
WHERE tenant_id = :authenticated_tenant_id
  AND destination_key = :recipient_key
  AND status = 'ACTIVE';
~~~

Sau khi lấy destination, kiểm tra installation cũng thuộc cùng tenant:

~~~sql
SELECT i.*
FROM slack_installation i
JOIN slack_destination d
  ON d.installation_id = i.id
 AND d.tenant_id = i.tenant_id
WHERE d.tenant_id = :authenticated_tenant_id
  AND d.id = :destination_id
  AND i.status = 'ACTIVE';
~~~

Trong ứng dụng, tenant ID phải đến từ authentication context đã được xác minh, không phải giá trị tùy ý do caller truyền trong JSON. Có thể dùng PostgreSQL Row-Level Security như một lớp phòng vệ bổ sung, nhưng vẫn cần kiểm tra tenant trong repository/service và bảo đảm connection pool đặt/reset session context an toàn.

## 7. Thiết kế installation resolver

Resolver nhận tenant context và recipient key, trả về một destination đã được kiểm tra:

~~~java
public record ResolvedSlackDestination(
    UUID tenantId,
    UUID installationId,
    String appId,
    String teamId,
    String channelId,
    TransportType transport,
    String credentialRef,
    long credentialVersion
) {}

public interface SlackDestinationResolver {
    ResolvedSlackDestination resolve(
        UUID authenticatedTenantId,
        String recipientKey
    );
}
~~~

Resolver cần thực hiện:

1. Kiểm tra tenant đang ACTIVE.
2. Tìm destination theo tenant ID và recipient key.
3. Kiểm tra destination đang ACTIVE.
4. Tải installation được tham chiếu.
5. Kiểm tra installation thuộc cùng tenant và đúng app.
6. Kiểm tra installation chưa REVOKED/DISABLED/REAUTH_REQUIRED.
7. Kiểm tra transport có credential reference hợp lệ.
8. Trả về resolved object không chứa giá trị token plaintext.

Không cho resolver nhận installation ID từ caller làm tham số lựa chọn credential. Nếu một tenant có nhiều Slack workspace, recipient key phải xác định rõ destination trong một installation; tránh quy tắc mơ hồ kiểu “gửi tới channel tên #support-alerts gần nhất”.

## 8. Lưu credential theo installation

Mỗi installation có bot token riêng. Không dùng một biến global SLACK_BOT_TOKEN cho ba workspace.

Metadata nên chứa:

| Trường | Ví dụ | Có phải secret? |
| --- | --- | --- |
| installation_id | UUID nội bộ | Không |
| app_id | A... | Không |
| team_id | T... | Không |
| bot_user_id | U... | Không |
| token_type | BOT | Không |
| credential_ref | secret path/version | Không, nhưng cần giới hạn quyền |
| token_version | 4 | Không |
| granted_scopes | chat:write | Không |
| status | ACTIVE | Không |
| token value | xoxb-... | Có |

Token value được lưu trong secret manager hoặc mã hóa bằng envelope encryption với KMS. Database giữ reference/version. Không ghi token vào exception, log, trace, metric label hoặc file seed. Quyền đọc secret phải được cấp cho workload gửi notification; không cấp cho mọi service chỉ vì chúng cùng chạy trong một namespace.

Nếu dùng Incoming Webhooks, mỗi webhook URL cũng là secret riêng gắn với installation/destination. Không giả định webhook của workspace A dùng được trong workspace B.

## 9. Credential resolver và cache version

Thiết kế resolver trả credential chỉ sau khi đã kiểm tra installation:

~~~java
public record SlackCredential(
    String token,
    CredentialType type,
    long version
) {}

public interface SlackCredentialResolver {
    SlackCredential resolveFor(
        UUID tenantId,
        UUID installationId,
        long expectedVersion
    );
}
~~~

Quy tắc:

- Kiểm tra tenant/installation mapping trước khi đọc secret.
- Kiểm tra status ACTIVE và credential type phù hợp với transport.
- So sánh token version với metadata hiện hành.
- Cache local chỉ lưu credential trong thời gian ngắn và kèm version.
- Khi rotate/revoke, phát invalidation event; instance offline phải phát hiện version cũ qua TTL/version check.
- Không trả credential qua API nghiệp vụ hoặc serialize vào DTO.
- Không log object chứa token; toString phải redacted hoặc tránh log object.

Nếu secret manager tạm thời không truy cập được, không fallback sang token của installation khác. Có thể dùng cache còn hiệu lực theo policy nếu status/version đã được xác minh; nếu không, defer job và phát cảnh báo vận hành.

## 10. Không tin team ID hoặc channel ID từ payload caller

Caller chỉ gửi recipient key, ví dụ support-critical. Backend lấy tenant từ security context rồi resolve channel ID nội bộ. Cách này tránh trường hợp tenant A thay channel ID trong request để cố gửi vào workspace B.

Nếu API cần hỗ trợ lựa chọn channel động, chỉ cho chọn từ danh sách destination đã được cấp quyền cho tenant. Kiểm tra destination thuộc installation nào và installation đó thuộc tenant hiện tại. Không nhận webhook URL hoặc Slack API URL tùy ý; điều này còn giúp tránh SSRF và lộ credential qua redirect.

Với inbound callback từ Slack, xác minh signature trước, sau đó resolve app/team/enterprise context tới installation. Không lấy installation chỉ bằng một ID do payload chưa xác minh cung cấp.

## 11. Tách dữ liệu notification và delivery theo tenant

Mọi bản ghi notification, attempt và audit cần gắn tenant ID. Các truy vấn quản trị hoặc dashboard cũng phải lọc tenant theo quyền của người xem.

Yêu cầu thực hiện:

- API list notification chỉ trả bản ghi tenant hiện tại.
- API get-by-ID phải kiểm tra tenant cùng ID; không trả dữ liệu nếu ID thuộc tenant khác.
- Worker claim job có thể xử lý nhiều tenant, nhưng mỗi job phải mang tenant ID và được kiểm tra lại trước khi resolve destination.
- Delivery attempt phải tham chiếu notification cùng tenant bằng composite foreign key hoặc ràng buộc tương đương.
- Audit event phải lưu tenant/install reference để điều tra.
- Export/report không được gộp payload hoặc channel details giữa các tenant.
- Dead-letter queue phải giữ tenant context nhưng không chứa token/webhook URL.

Có thể áp dụng repository base class hoặc tenant-aware query helper để giảm khả năng quên điều kiện tenant. Tuy nhiên, vẫn cần test negative để chứng minh isolation.

## 12. Chọn phạm vi rate limit

Không dùng một bộ đếm local cho mỗi JVM. Nếu bốn worker replica mỗi replica gửi một request mỗi giây, tổng hệ thống có thể phát bốn request mỗi giây. Shared limiter cần phối hợp tất cả replica.

Xác định các quota cần mô hình hóa theo tài liệu Slack hiện hành và response thực tế:

- App/workspace hoặc installation + Web API method.
- Workspace + method khi Slack áp dụng quota theo workspace.
- Channel + message posting khi cần giới hạn tốc độ gửi vào từng channel.
- Transport riêng nếu Incoming Webhooks và Web API có chính sách vận hành khác nhau.
- Shared cooldown được cập nhật khi nhận HTTP 429.

Không mặc định mọi method có cùng quota, cũng không mặc định mọi rate limit chỉ theo channel. Hãy giữ policy ở cấu hình có version và có thể thay đổi theo method/tier. Tôn trọng Retry-After do Slack trả về; không hard-code một con số duy nhất cho mọi API.

## 13. Thiết kế rate-limit key

Tạo key theo phạm vi quota thực tế, ví dụ:

~~~text
slack:rl:{app_id}:{team_id}:{method}
slack:rl:{app_id}:{team_id}:chat.postMessage:{channel_id}
slack:cooldown:{app_id}:{team_id}:{method}
~~~

Các key trên là ký pháp placeholder; khi tạo key thật, thay phần trong ngoặc nhọn bằng cùng một hash tag chứa app và team ID thực tế, ví dụ:

~~~text
slack:rl:{A123:T456}:chat.postMessage
slack:rl:{A123:T456}:channel:C789
slack:cooldown:{A123:T456}:chat.postMessage
~~~

Với Redis Cluster, các key cần cập nhật nguyên tử phải có cùng hash tag để nằm trong một hash slot. Nếu request cần tiêu thụ token từ bucket workspace và bucket channel, script phải kiểm tra cả hai rồi mới trừ token; không được trừ một bucket trước và thất bại ở bucket còn lại mà không có cơ chế bù.

Dùng app ID và team ID làm namespace để tránh chia sẻ quota giữa hai Slack app hoặc workspace không liên quan. Không đưa token value vào key. Channel ID có thể dùng trong key limiter vì đây là dữ liệu nội bộ của Redis, nhưng không đưa channel ID thành metric label nếu cardinality lớn.

## 14. Cập nhật limiter nguyên tử và dùng thời gian từ server

Token bucket cần thao tác nguyên tử:

1. Đọc token count và thời điểm cập nhật.
2. Tính token được refill theo elapsed time.
3. Kiểm tra cooldown.
4. Kiểm tra tất cả bucket áp dụng.
5. Nếu đủ, trừ token và trả allowed.
6. Nếu thiếu, trả retryAt/secondsToWait mà không giữ worker thread ngủ.

Với Redis, có thể dùng Lua script để thực hiện trong một thao tác. Lấy thời gian từ Redis TIME thay vì dựa vào đồng hồ của từng JVM. Cấu hình capacity, refill rate, request cost và TTL theo policy được quản lý.

Nếu Redis không truy cập được, áp dụng fail policy đã chọn. Với notification không khẩn cấp, thường có thể defer job trong database cho tới khi limiter phục hồi. Không để từng replica tự chuyển sang quota local tối đa vì tổng lưu lượng sẽ nhân lên theo số instance.

## 15. Xử lý HTTP 429 và Retry-After

Khi một worker nhận HTTP 429:

1. Đọc Retry-After và xác định method/workspace/channel scope phù hợp.
2. Cập nhật shared cooldown trong limiter.
3. Đặt available_at cho notification theo thời điểm được phép thử lại.
4. Lưu attempt outcome là RATE_LIMITED/DEFERRED.
5. Nhả lease job sau khi cập nhật trạng thái có điều kiện owner/version.
6. Worker khác kiểm tra cooldown chung trước khi gửi.
7. Thêm jitter có giới hạn khi schedule để tránh nhiều job được phát lại cùng lúc.

Nếu header thiếu hoặc không hợp lệ, dùng backoff có giới hạn theo method policy và log error category đã chuẩn hóa. Không retry liên tục, không ngủ Thread.sleep trong worker và không chỉ trì hoãn instance đã nhận 429.

## 16. Ngăn một workspace làm nghẽn workspace khác

Không nên dùng một queue FIFO toàn cục nếu một tenant có thể tạo backlog lớn hoặc bị rate limit dài. Tách scheduling theo tenant/workspace hoặc destination partition để các job độc lập tiếp tục tiến triển.

Một chính sách công bằng có thể:

- Giới hạn số job in-flight tối đa theo tenant.
- Giới hạn số worker đồng thời theo installation.
- Giữ hàng đợi riêng hoặc virtual queue theo workspace.
- Ưu tiên notification critical trong giới hạn policy.
- Không cho một tenant chiếm toàn bộ worker pool.
- Khi workspace A bị 429, defer job A nhưng vẫn cho workspace B gửi nếu bucket B còn quota.

Fair scheduling không được phá quota Slack. Một worker chỉ dispatch khi mọi bucket bắt buộc đều cho phép. Ngược lại, cooldown của workspace A không nên áp dụng lên workspace B nếu Slack không chỉ ra phạm vi quota chung rộng hơn.

## 17. Bài tập phần A — Xây dựng installation registry

**Nhiệm vụ**

Tạo ba tenant và ba Slack installations test. Mỗi installation có app ID, team ID, bot user ID, token reference, token version và status riêng. Tạo ít nhất hai destination cho mỗi tenant, trong đó một destination dùng Web API và một destination có thể dùng Incoming Webhook.

**Yêu cầu thực hiện**

1. Tạo migration SQL cho các bảng tenant, installation, destination và credential metadata.
2. Thêm unique constraints để không thể gắn cùng destination key vào hai destination trong một tenant.
3. Thêm composite foreign key hoặc service validation để destination và installation luôn cùng tenant.
4. Tạo repository method resolve destination theo authenticated tenant ID + recipient key.
5. Tạo seed data chỉ chứa fake credential references.
6. Viết test khi tenant A yêu cầu recipient key chỉ tồn tại ở tenant B.

**Kết quả mong đợi**

- Resolver trả đúng installation và channel ID.
- Không có token plaintext trong database seed.
- Không thể resolve destination của tenant khác chỉ bằng cách đoán recipient key hoặc UUID.

## 18. Bài tập phần B — Gửi notification bằng đúng credential

**Nhiệm vụ**

Tạo NotificationService nhận tenant context, recipient key, notification type và payload reference. Service resolve destination, installation, credential rồi chọn transport.

**Yêu cầu thực hiện**

1. Tạo SlackDestinationResolver và SlackCredentialResolver.
2. Dùng token fake riêng cho ba installation trong test.
3. WebApiTransport gọi mock Slack endpoint và ghi nhận Authorization token đã chọn trong test assertion an toàn.
4. IncomingWebhookTransport chỉ nhận URL từ secret resolver, không nhận URL từ caller.
5. Ghi delivery attempt với tenant, installation, transport và outcome.
6. Khi installation REVOKED hoặc REAUTH_REQUIRED, không dispatch.
7. Khi credential version thay đổi, cache cũ phải bị invalidation hoặc hết hạn theo policy.

Không in token thật hoặc token giả đầy đủ ra test log. Có thể assert bằng test double kiểm tra credential identity nội bộ thay vì ghi header vào output.

**Kết quả mong đợi**

- Notification tenant-north chỉ dùng credential của installation North.
- Notification tenant-central chỉ dùng credential Central.
- Notification tenant-south chỉ dùng credential South.
- Không có đường fallback sang token của tenant khác khi resolver thất bại.

## 19. Bài tập phần C — Rate limiter phân tán

**Nhiệm vụ**

Tạo DistributedSlackRateLimiter với Redis token bucket. Cấu hình riêng workspace/method bucket và channel bucket cho message posting.

**Yêu cầu thực hiện**

1. Định nghĩa policy capacity/refill rate bằng cấu hình test.
2. Tạo Redis Lua script atomic để refill, kiểm tra cooldown và consume bucket.
3. Dùng Redis TIME cho phép tính elapsed.
4. Cập nhật shared cooldown khi Slack mock trả HTTP 429 cùng Retry-After.
5. Hai worker replica phải dùng chung keyspace.
6. Job bị defer phải được ghi available_at và nhả lease.
7. Mô phỏng Redis outage và kiểm tra fail policy.
8. Kiểm tra workspace A bị cooldown không chặn workspace B nếu quota scope độc lập.

**Kết quả mong đợi**

Với test policy capacity 2 và refill 1 token/giây cho một bucket, hai request đầu được phép, request thứ ba bị defer với thời gian chờ phù hợp. Hai worker không thể cùng tiêu thụ một token cuối cùng. Khi A nhận 429 có cooldown 10 giây, các request thuộc key A bị defer trong thời gian đó; key B vẫn có thể được cấp phép theo policy riêng.

Các con số trên chỉ dùng trong test; không mô tả quota Slack production. Production policy phải dựa vào tài liệu Slack và Retry-After thực tế.

## 20. Bài tập phần D — Chạy nhiều worker và kiểm tra lease

**Nhiệm vụ**

Chạy ít nhất hai worker instance cùng đọc job table. Dùng DB-backed lease để bảo đảm một job chỉ có một owner hợp lệ tại một thời điểm.

**Yêu cầu thực hiện**

- Claim job bằng transaction và cơ chế như SELECT FOR UPDATE SKIP LOCKED nếu dùng PostgreSQL.
- Lease có owner, expiry và fencing version.
- Heartbeat chỉ renew khi owner/version còn hợp lệ.
- Mọi cập nhật result/defer/fail đều có điều kiện owner/version.
- Worker mất lease không được tiếp tục ghi trạng thái.
- Worker crash trước dispatch cho phép reclaim sau expiry.
- Timeout sau khi dispatch có thể đã tới Slack phải chuyển UNKNOWN hoặc reconciliation, không retry mù.

**Kết quả mong đợi**

Hai worker không xử lý đồng thời cùng một lease version. Worker cũ sau khi mất lease không thể ghi đè kết quả worker mới. Test chứng minh việc reclaim không tự động tạo thêm Slack message khi lần gửi trước có kết quả UNKNOWN.

## 21. Bài tập phần E — Token rotation và cache invalidation

**Nhiệm vụ**

Mô phỏng token của workspace Central được rotate từ version 3 sang version 4 trong khi ba worker đang chạy.

**Yêu cầu thực hiện**

1. Lưu version mới trong secret store trước khi kích hoạt.
2. Dùng distributed refresh lease/lock để chỉ một worker thực hiện refresh.
3. Cập nhật credential reference, expiry và version nguyên tử.
4. Publish invalidation event.
5. Mỗi worker xóa cache version 3 và nạp version 4.
6. Nếu installation chuyển REVOKED, worker không dùng cache cũ.
7. Nếu secret store tạm lỗi, worker defer thay vì mượn token từ workspace khác.

**Kết quả mong đợi**

Không có hai refresh đồng thời cho cùng installation. Sau khi version 4 active, các worker dùng version mới; workspace North và South không bị thay đổi token. Revoke Central khiến Central dừng gửi, nhưng không ảnh hưởng installation khác.

## 22. Ma trận kiểm thử tenant và credential isolation

| Test case | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Tenant A chọn destination A | Gửi recipient key hợp lệ | Dùng installation/token A. |
| Tenant A đoán destination B | Gửi recipient key của B | 404/403 theo policy, không đọc secret B. |
| Tenant A gửi installation ID B | Thử truyền ID ngoài API contract | Bị bỏ qua hoặc từ chối; resolver dùng auth context. |
| Destination A trỏ installation B | Tạo fixture không hợp lệ | Constraint/service validation từ chối. |
| Token A bị revoke | Gửi notification A | A chuyển REAUTH_REQUIRED/REVOKED; B và C vẫn hoạt động. |
| Token B rotate | Gửi đồng thời qua nhiều worker | Tất cả worker chuyển sang version mới. |
| Webhook A bị thay | Gửi notification B | Không đọc hoặc sử dụng webhook A. |
| Channel name giống nhau | Gửi tới từng tenant | Channel ID thuộc đúng workspace được dùng. |
| Caller truyền webhook URL ngoài | Gửi URL tùy ý | API không chấp nhận URL làm destination. |
| Worker cache token cũ | Revoke/rotate trong khi worker đang chạy | Cache bị invalidation/version check; không tiếp tục dùng token revoked. |

Bổ sung test cho tenant inactive, installation disabled, enterprise context không đầy đủ, channel không còn tồn tại và destination bị disable.

## 23. Ma trận kiểm thử rate limit và concurrency

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai worker consume token cuối cùng đồng thời | Chỉ một worker được cấp phép. |
| Workspace A hết quota | Job A được defer; workspace B tiếp tục nếu bucket B còn quota. |
| Channel A bị 429 | Cooldown áp dụng đúng key scope đã cấu hình. |
| HTTP 429 có Retry-After | available_at và shared cooldown theo header. |
| HTTP 429 thiếu Retry-After | Backoff policy có giới hạn, không retry liên tục. |
| Redis unavailable | Fail policy thống nhất; không mở quota local không giới hạn. |
| Redis phục hồi | Backlog được drain theo bucket rate, không burst. |
| Một tenant có backlog lớn | Tenant khác vẫn có worker capacity theo fairness policy. |
| Worker chết sau khi consume token | Không tự động hoàn token nếu không thể chứng minh request chưa dispatch; áp dụng policy an toàn. |
| Nhiều replica tăng đột ngột | Tổng quota vẫn do shared limiter điều phối. |

Phân biệt concurrency limit với rate limit: semaphore giới hạn số request đồng thời, còn token bucket giới hạn tốc độ theo thời gian. Có thể cần cả hai.

## 24. Kịch bản diễn tập end-to-end

Thực hiện theo thứ tự sau trên môi trường test:

1. Cài Slack app vào ba workspace và lưu installation metadata.
2. Tạo destination key riêng cho từng tenant.
3. Gửi một notification thử cho mỗi tenant.
4. Kiểm tra bot identity, channel ID và message format tại từng workspace.
5. Khởi động hai worker instance.
6. Enqueue tối thiểu 20 notification cho mỗi tenant với idempotency key riêng.
7. Giới hạn test bucket thấp để tạo tình huống defer.
8. Cho mock Slack trả HTTP 429 cho workspace North với Retry-After.
9. Xác nhận North defer trong shared cooldown trong khi Central/South vẫn gửi theo quota riêng.
10. Rotate token Central và xác minh cache invalidation trên cả hai worker.
11. Revoke token South và xác nhận chỉ South bị dừng.
12. Thử truy cập destination hoặc notification của tenant khác bằng API.
13. Dừng đột ngột một worker khi đang giữ lease; xác minh reclaim và UNKNOWN handling.
14. Kiểm tra audit, metrics, traces và log redaction.

Ghi lại kết quả từng bước, thời gian queue, số attempt, số lần defer, số accepted, số UNKNOWN và các test isolation bị từ chối.

## 25. Deliverables cần nộp

Tạo một thư mục kết quả trong project bài thực hành của bạn, gồm:

- Migration SQL và sơ đồ quan hệ dữ liệu.
- Seed data cho ba tenant/installation, không chứa secret thật.
- Installation/destination resolver và credential resolver.
- Token store abstraction cùng cache version/invalidation.
- Distributed rate limiter và Redis Lua script.
- Job lease repository và worker coordination.
- Unit test cho resolver, tenant isolation và credential selection.
- Integration test cho DB constraints, Redis atomicity và concurrency.
- Báo cáo diễn tập end-to-end với số liệu và ảnh/log đã redacted.
- Runbook ngắn cho invalid_auth, missing_scope, HTTP 429, Redis outage, token rotation và tenant mapping error.

Không đưa token, webhook URL, Signing Secret hoặc nội dung notification nhạy cảm vào deliverables. Nếu dùng ảnh chụp Slack workspace, che tên người dùng hoặc dữ liệu khách hàng không cần thiết.

## 26. Tiêu chí nghiệm thu

Bài thực hành được xem là đạt khi:

- Ba tenant gửi notification vào đúng workspace và đúng channel.
- Credential được resolve theo installation; không có token global dùng chung.
- Caller không thể chọn installation, channel hoặc webhook URL của tenant khác.
- Mọi truy vấn notification/destination/attempt đều được tenant-scope.
- Database constraint ngăn destination và installation khác tenant được liên kết.
- Token store có secret reference/encryption, version và status.
- Token rotation chỉ refresh một lần cho mỗi installation và cache được invalidation.
- Shared rate limiter hoạt động đúng khi có ít nhất hai worker.
- HTTP 429 cập nhật cooldown mà mọi replica đều quan sát.
- Workspace bị cooldown không làm nghẽn workspace khác khi quota độc lập.
- Lease và fencing ngăn stale worker ghi đè trạng thái.
- Timeout sau dispatch được phân loại UNKNOWN khi kết quả chưa rõ.
- Có test concurrency và test negative cho tenant isolation.
- Logs/traces/metrics không chứa token hoặc webhook URL.
- Có runbook và báo cáo diễn tập tái hiện được.

Một bài làm chỉ gửi thành công ở happy path nhưng không có negative tests, shared limiter hoặc token isolation chưa đáp ứng yêu cầu.

## 27. Câu hỏi tự đánh giá

1. Vì sao không thể dùng một bot token global cho nhiều workspace?
2. Vì sao recipient key an toàn hơn việc nhận trực tiếp channel ID hoặc webhook URL từ caller?
3. Những bảng nào cần tenant_id và composite foreign key?
4. Vì sao local token bucket không đủ khi có nhiều worker replica?
5. Rate-limit key cần phân biệt app, workspace, method và channel trong trường hợp nào?
6. Khi một workspace nhận HTTP 429, vì sao không nên mặc định dừng toàn bộ workspace khác?
7. Vì sao token cache cần version và invalidation event?
8. Điều gì xảy ra nếu hai worker cùng refresh một refresh token?
9. Lease/fencing token bảo vệ được điều gì và không bảo vệ được điều gì khi gọi Slack API?
10. Vì sao timeout sau dispatch có thể phải chuyển UNKNOWN thay vì retry ngay?

## 28. Gợi ý mở rộng

Sau khi hoàn thành yêu cầu chính, có thể mở rộng:

- Dùng PostgreSQL Row-Level Security cùng tenant-aware repository.
- Tách worker deployment và scale theo queue age nhưng vẫn tuân thủ Slack quota.
- Thêm fair scheduler theo tenant và priority.
- Thêm destination health state để tự động disable mapping lỗi.
- Dùng OpenTelemetry trace links giữa API enqueue và worker dispatch.
- Thêm audit cho OAuth reinstall, scope change, token rotate và revoke.
- Kiểm thử Redis failover và database failover.
- Xây dashboard theo tenant segment có cardinality được kiểm soát.

Các phần mở rộng không được làm yếu các điều kiện isolation đã nghiệm thu.

## 29. Kết luận thực hành

Hệ thống đa workspace cần tách rõ tenant nội bộ, Slack app, installation, bot identity, destination và credential. Mỗi notification phải được resolve từ tenant context đã xác thực; mọi dữ liệu và quan hệ liên quan cần được tenant-scope. Token và webhook URL phải thuộc đúng installation, được lưu an toàn và quản lý bằng version. Không dùng một biến token global hoặc cho caller chọn credential trực tiếp.

Rate limit cần được điều phối giữa các replica bằng shared limiter có thao tác nguyên tử, bucket theo phạm vi quota thực tế và cooldown dùng chung khi Slack trả 429. Lease/fencing phối hợp worker nhưng không tạo exactly-once cho HTTP side effect bên ngoài; timeout sau dispatch có thể cần UNKNOWN và reconciliation. Khi hoàn thành bài tập, bạn phải chứng minh cả đường gửi thành công lẫn các tình huống bị từ chối, bị defer, token bị rotate/revoke và worker gặp lỗi. Đó là cơ sở để scale Slack notification service mà vẫn giữ ranh giới dữ liệu, credential và quota của từng workspace.
