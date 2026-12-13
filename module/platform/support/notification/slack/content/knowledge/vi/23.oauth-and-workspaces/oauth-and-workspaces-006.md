# Token rotation, thời hạn access token và lưu refresh token an toàn

Một Slack app được cài ở nhiều workspace có thể sở hữu nhiều bộ credential khác nhau. Mỗi installation có thể có bot token riêng; một số tính năng còn dùng user token hoặc app-level token. Khi bật token rotation, access token có thời hạn và refresh token phải được thay mới sau mỗi lần sử dụng.

Nếu ứng dụng Java/Spring chỉ lưu một bot token trong biến môi trường và dùng mãi mãi, nó sẽ không xử lý được vòng đời token xoay vòng hoặc nhiều workspace. Nếu nhiều worker cùng dùng một refresh token, một worker có thể đổi token thành công trong khi worker khác tiếp tục dùng refresh token cũ và thất bại. Nếu lưu refresh token dạng plaintext hoặc ghi nó vào log, kẻ có được token có thể tiếp tục cấp credential mới.

Bài học này trình bày cách hiểu vòng đời OAuth của Slack, bật và chuyển đổi token rotation, lên lịch refresh trước hạn, lưu cặp token an toàn, đồng bộ nhiều installation và xử lý lỗi khi refresh. Ví dụ tập trung vào bot token cho hệ thống gửi thông báo Slack bằng Web API trong Java/Spring, đồng thời phân biệt user token, app-level token và Incoming Webhook URL.

## 1. Phân biệt các loại credential của Slack

Trước khi thiết kế kho lưu trữ, cần xác định token đang đại diện cho ai và được dùng ở phạm vi nào.

| Loại credential | Phạm vi | Công dụng thường gặp | Phạm vi lưu trữ |
|---|---|---|---|
| Bot access token | Một app installation trong workspace hoặc Enterprise Grid | Gửi message, đọc dữ liệu theo bot scopes | Theo installation |
| User access token | Một người dùng đã cấp quyền cho app trong workspace | Thực hiện thao tác theo danh tính người dùng và user scopes | Theo installation và user |
| App-level token | Slack app, dùng cho các API cấp app | Mở Socket Mode connection, một số API cấp ứng dụng | Theo Slack app |
| Incoming Webhook URL | Một webhook destination được cấu hình khi cài app | Gửi message tới channel đã gắn với webhook | Theo destination |
| Client ID / Client Secret | Slack app | Thực hiện OAuth và refresh token | Secret cấu hình của app |

Đối với hệ thống thông báo, bot token thường là lựa chọn phù hợp vì bot hoạt động theo installation của app, không phụ thuộc tài khoản người dùng đã cài đặt. User token chỉ nên được lưu nếu tính năng thực sự cần quyền hoặc danh tính của người dùng đó.

App-level token dùng cho API cấp app như Socket Mode; không dùng nó thay bot token để gọi `chat.postMessage`. Incoming Webhook URL cũng không phải OAuth access token: nó là credential riêng của destination và không được refresh bằng `oauth.v2.access`.

Không gom tất cả credential vào một trường `slackToken`. Hãy lưu `token_type`, installation hoặc principal tương ứng và scope của từng credential.

## 2. Token rotation thay đổi vòng đời access token như thế nào?

Khi chưa bật token rotation, OAuth access token của Slack thường tồn tại lâu dài cho tới khi bị revoke hoặc installation bị gỡ. Khi bật rotation cho các token granular được hỗ trợ, access token trở thành token ngắn hạn.

Theo tài liệu Slack:

- Access token xoay vòng có thời hạn **12 giờ**.
- Response trả `expires_in` với số giây còn hiệu lực; giá trị hiện tại là `43200`.
- Mỗi lần refresh trả về một access token mới và một refresh token mới.
- Refresh token được thiết kế để sử dụng một lần.
- Refresh token cũ bị thu hồi sau một khoảng grace period ngắn.
- Ứng dụng phải lưu refresh token mới để dùng cho chu kỳ tiếp theo.

Luồng:

~~~text
Access token A + Refresh token A
             |
             | oauth.v2.access
             | grant_type=refresh_token
             v
       Slack OAuth API
             |
             v
Access token B + Refresh token B
             |
             | lưu cặp token mới
             v
Dùng Access token B
             |
             | trước khi hết hạn
             v
Refresh token B -> Access token C + Refresh token C
~~~

Không được giữ refresh token A rồi dùng lại ở chu kỳ tiếp theo. Sau khi refresh thành công, ứng dụng phải chuyển sang refresh token B.

Cũng không nên hard-code rằng mọi access token luôn có đúng 12 giờ. Hãy lấy `expires_in` từ response và tính `expires_at` từ thời điểm nhận response. Giá trị 12 giờ là thông tin hiện tại của Slack; trường `expires_in` mới là dữ liệu cần dùng trong code.

## 3. Những token nào có thể được xoay vòng?

Slack hỗ trợ token rotation cho granular bot token, user token và app-level token theo cấu hình tương ứng.

### 3.1. Bot token và user token

Bật `token_rotation_enabled` trong cấu hình app. Khi bật, token mới được cấp theo cơ chế rotation và access token có thời hạn. Bot token và user token có refresh token riêng; không dùng refresh token của bot để làm mới user token hoặc ngược lại.

Đối với hệ thống thông báo, bot token thường là credential chính. Nếu app cũng dùng user token, mỗi người dùng có token và refresh token riêng, nên phải lưu theo user ID.

### 3.2. App-level token

App-level token có cơ chế bật rotation riêng trong phần App-Level Tokens hoặc app manifest qua `settings.app_level_token_rotation_enabled`.

App-level token xoay vòng được dùng ở nơi chấp nhận app-level token, ví dụ `apps.connections.open` khi dùng Socket Mode. Đây vẫn là token cấp app, không phải bot token của từng workspace.

App-level rotation có các đặc điểm riêng:

- Chỉ app đủ điều kiện mới có thể bật.
- Slack yêu cầu app thuộc loại granular bot; workflow app không đủ điều kiện cho app-level token rotation.
- Token mới tạo sau khi bật mới tham gia rotation; token cũ không tự chuyển sang rotation.
- Access token xoay vòng hết hạn sau 12 giờ.
- Mỗi refresh token chỉ dùng một lần.
- Slack cho phép tối đa hai access token app-level đang hoạt động để có thể refresh trước hạn mà không làm gián đoạn connection đang mở.

Lưu app-level credential ở bảng riêng theo `app_id`; không gắn nó vào một workspace installation tùy ý.

### 3.3. Incoming Webhooks không đi qua token rotation

Incoming Webhook URL là một secret URL được cấp cho destination. Nó không có cặp access/refresh token và không được làm mới bằng `oauth.v2.access`.

Hãy bảo vệ webhook URL như một credential: mã hóa khi lưu, không ghi log, chỉ cho sender được phép đọc và thay thế URL khi webhook bị thu hồi hoặc cấu hình lại.

## 4. Bật token rotation và chuẩn bị migration

Token rotation là thay đổi vòng đời credential. Slack cảnh báo rằng sau khi bật, không thể tắt lại bằng thao tác thông thường trong app settings. Vì vậy, cần chuẩn bị quy trình refresh và kiểm thử trước khi bật trên production.

Quy trình đề xuất:

1. Kiểm kê bot token, user token và app-level token hiện đang dùng.
2. Xác định installation/workspace và chức năng sử dụng từng token.
3. Triển khai kho lưu trữ có thể giữ access token, refresh token, expiry và version.
4. Triển khai refresh worker, khóa chống refresh đồng thời và cảnh báo hết hạn.
5. Kiểm thử trên development workspace.
6. Bật token rotation cho app hoặc loại token tương ứng.
7. Chuyển các long-lived access token hiện có bằng `oauth.v2.exchange`.
8. Xác minh token mới hoạt động và lưu cặp token đầu tiên.
9. Theo dõi ít nhất một chu kỳ refresh đầy đủ trước khi mở rộng rollout.

Bật rotation không tự biến mọi token cũ thành token ngắn hạn. Các token hiện hữu cần được chuyển đổi theo hướng dẫn Slack.

### 4.1. Chuyển đổi token dài hạn bằng oauth.v2.exchange

Với access token dài hạn hiện có, gọi `oauth.v2.exchange` một lần để đổi nó thành access token ngắn hạn và refresh token:

~~~http
POST https://slack.com/api/oauth.v2.exchange
Content-Type: application/x-www-form-urlencoded

client_id=YOUR_CLIENT_ID
&client_secret=YOUR_CLIENT_SECRET
&token=EXISTING_ACCESS_TOKEN
~~~

Response mẫu đã rút gọn:

~~~json
{
  "ok": true,
  "access_token": "xoxe.xoxb-1-...",
  "expires_in": 43200,
  "refresh_token": "xoxe-1-...",
  "token_type": "bot",
  "scope": "chat:write",
  "bot_user_id": "U123456",
  "app_id": "A123456",
  "team": {
    "id": "T123456",
    "name": "example-workspace"
  }
}
~~~

Các giá trị token trong ví dụ chỉ là placeholder, không phải credential dùng được.

Một access token chỉ có thể được exchange theo cách này một lần. Sau lần chuyển đổi đầu tiên, Slack sẽ làm token dài hạn ban đầu hết hiệu lực theo quy trình migration. Không tự gọi `auth.revoke` trên token cũ để “dọn dẹp”; điều đó có thể làm hỏng installation và buộc người dùng cài lại app. Có thể dùng `auth.test` để xác minh token cũ không còn hoạt động theo hướng dẫn Slack.

Sau khi nhận response, lưu ngay access token mới, refresh token mới, token type, scopes và expiry vào đúng installation. Không chỉ lưu access token rồi bỏ refresh token.

## 5. Refresh access token bằng oauth.v2.access

Các lần refresh tiếp theo dùng `oauth.v2.access` với `grant_type=refresh_token`.

Request:

~~~http
POST https://slack.com/api/oauth.v2.access
Content-Type: application/x-www-form-urlencoded

client_id=YOUR_CLIENT_ID
&client_secret=YOUR_CLIENT_SECRET
&grant_type=refresh_token
&refresh_token=CURRENT_REFRESH_TOKEN
~~~

Response thành công có dạng:

~~~json
{
  "ok": true,
  "access_token": "xoxe.xoxb-1-new-access...",
  "expires_in": 43200,
  "refresh_token": "xoxe-1-new-refresh...",
  "token_type": "bot",
  "scope": "chat:write",
  "app_id": "A123456",
  "team": {
    "id": "T123456"
  }
}
~~~

Ứng dụng cần kiểm tra:

- HTTP request có hoàn tất không.
- JSON có `ok: true` không.
- Có access token mới không.
- Có refresh token mới không.
- `expires_in` có giá trị dương không.
- `token_type`, `scope`, `app_id` và workspace có phù hợp với credential đang refresh không.

HTTP 200 không đồng nghĩa OAuth operation thành công. Slack có thể trả JSON `ok: false`; hãy kiểm tra trường `ok` và `error` trước khi thay đổi credential hiện tại.

Không dùng refresh token trong query string hoặc log request. Gửi dữ liệu qua HTTPS bằng POST form body; không ghi Authorization header, client secret hoặc token vào exception message.

## 6. Tính expires_at và lên lịch refresh trước hạn

Sau khi nhận response, tính:

\[
expires\_at = received\_at + expires\_in
\]

Ví dụ response có `expires_in = 43200`, ứng dụng nhận lúc 08:00 UTC:

~~~text
received_at = 08:00
expires_in  = 12 giờ
expires_at  = 20:00
~~~

Không đợi đến đúng `expires_at` mới refresh. Worker nên refresh trước một khoảng an toàn để tránh token hết hạn trong lúc Slack API chậm, scheduler trễ hoặc ứng dụng restart.

Một chính sách ví dụ:

- Lên lịch refresh khi còn 30 phút trước `expires_at`.
- Thêm jitter nhỏ để nhiều installation không refresh cùng một thời điểm.
- Nếu hệ thống tạm ngừng, kiểm tra expiry ngay khi khởi động.
- Nếu refresh thất bại tạm thời, retry có backoff nhưng phải còn đủ thời gian trước expiry.
- Nếu token đã hết hạn, refresh ngay nếu refresh token còn hợp lệ.

Khoảng 30 phút chỉ là giá trị khởi đầu. Chọn margin theo latency, lịch triển khai, khả năng retry và số lượng installation. Luôn tính từ `expires_in` của response thay vì giả định mọi token có cùng thời hạn.

### 6.1. Không refresh quá sớm hoặc quá thường xuyên

Slack áp dụng giới hạn hai access token hoạt động khi credential được refresh lặp lại nhiều lần trước thời hạn. Nếu ứng dụng refresh liên tục mỗi vài phút, token cũ nhất có thể bị thu hồi khi vượt giới hạn.

Vì vậy:

- Chỉ refresh khi tới ngưỡng đã cấu hình.
- Kiểm tra lại expiry sau khi lấy khóa refresh.
- Không refresh lại chỉ vì một request API chậm nếu access token vẫn còn đủ hạn.
- Không tạo nhiều scheduler độc lập cùng refresh một credential.
- Không chạy refresh định kỳ với cron ngắn mà bỏ qua `expires_at`.

### 6.2. Lưu thời điểm từ response

Dùng `Clock` để kiểm thử và tính expiry nhất quán:

~~~java
Instant receivedAt = clock.instant();
Instant expiresAt = receivedAt.plusSeconds(response.expiresIn());
~~~

Nếu response không có `expires_in` hoặc giá trị không hợp lệ, không tự gán 12 giờ rồi coi credential đã hợp lệ. Đưa lần refresh vào trạng thái lỗi có thể xử lý và phát cảnh báo.

## 7. Lưu installation và token theo nhiều workspace

Một Slack app được cài vào nhiều workspace sẽ có nhiều installation. Bot token của workspace A không đại diện cho workspace B, kể cả khi cả hai cài cùng một app.

Với Enterprise Grid, có thể gặp organization-wide installation. Khi đó `enterprise_id` có giá trị và `team_id` có thể không được đặt theo cách của một installation cấp workspace.

Một mô hình installation:

~~~sql
CREATE TABLE slack_installation (
    installation_id UUID PRIMARY KEY,
    app_id VARCHAR(32) NOT NULL,
    enterprise_id VARCHAR(32),
    team_id VARCHAR(32),
    is_enterprise_install BOOLEAN NOT NULL DEFAULT FALSE,
    installed_by_user_id VARCHAR(32),
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

Mỗi installation có ID nội bộ ổn định. Không dùng riêng `team_id` làm primary key vì app có thể được cài theo cấp Enterprise và một app có nhiều kiểu installation.

Bảng credential cho bot và user token:

~~~sql
CREATE TABLE slack_oauth_credential (
    credential_id UUID PRIMARY KEY,
    installation_id UUID NOT NULL
        REFERENCES slack_installation(installation_id),
    token_type VARCHAR(24) NOT NULL,
    principal_id VARCHAR(32) NOT NULL DEFAULT '',
    access_token_ciphertext BYTEA NOT NULL,
    refresh_token_ciphertext BYTEA NOT NULL,
    scopes TEXT,
    expires_at TIMESTAMPTZ NOT NULL,
    token_version BIGINT NOT NULL DEFAULT 1,
    last_rotated_at TIMESTAMPTZ,
    refresh_status VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    refresh_lease_owner VARCHAR(64),
    refresh_lease_until TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (installation_id, token_type, principal_id)
);
~~~

Quy ước:

- `token_type = bot`, `principal_id = ''` cho bot token của installation.
- `token_type = user`, `principal_id = user_id` cho user token.
- `installation_id` liên kết credential với workspace hoặc Enterprise installation.
- `token_version` tăng sau mỗi lần thay cặp token.
- `refresh_status` theo dõi credential đang hoạt động, refresh hoặc cần cài đặt lại.

Dùng một quy tắc chuẩn hóa cho `principal_id` để tránh `NULL` làm sai hành vi unique constraint giữa các database. Nếu schema hỗ trợ partial unique index, có thể dùng index riêng cho bot và user token.

App-level token nên có bảng credential riêng theo `app_id`, vì nó thuộc phạm vi app chứ không thuộc một installation cụ thể.

## 8. Resolve đúng installation khi gửi thông báo

Khi event đến từ Slack, dùng thông tin workspace/Enterprise để tìm installation tương ứng. Khi một service nghiệp vụ yêu cầu gửi message, routing layer phải xác định installation trước khi lấy token.

Ví dụ:

~~~text
Incoming business event
        |
        v
Resolve workspace / enterprise
        |
        v
Find Slack installation
        |
        v
Find bot credential for installation
        |
        v
Check token expiry and refresh status
        |
        v
Get current access token
        |
        v
Slack Web API sender
~~~

Không dùng một singleton `SLACK_BOT_TOKEN` cho mọi workspace nếu app được cài nhiều nơi. Một biến cấu hình có thể dùng cho development workspace duy nhất, nhưng production multi-workspace cần installation store.

Các thông tin cần dùng để resolve:

- `app_id` để chọn đúng Slack app.
- `enterprise_id` nếu installation cấp Enterprise.
- `team_id` nếu installation cấp workspace.
- `user_id` nếu cần user token.
- `token_type` để chọn bot, user hoặc app-level credential.

Nếu không tìm thấy installation hoặc credential, trả lỗi routing rõ ràng. Không fallback sang token của workspace mặc định vì có thể gửi nhầm dữ liệu sang tổ chức khác.

## 9. Bảo vệ refresh token và access token khi lưu trữ

Refresh token có giá trị cao vì nó có thể cấp access token mới. Bảo vệ nó ít nhất nghiêm ngặt như access token; trong nhiều hệ thống nên áp dụng quyền truy cập chặt hơn.

Các biện pháp nên có:

1. **Mã hóa khi lưu**: dùng envelope encryption hoặc KMS; không lưu token plaintext trong database.
2. **Tách khóa mã hóa khỏi database**: key encryption key nằm trong KMS/secret manager, không nằm cùng bảng token.
3. **Giới hạn quyền đọc**: chỉ OAuth/token service và sender được cấp quyền cần thiết mới đọc được credential.
4. **TLS khi truyền**: cả khi gọi Slack lẫn khi service nội bộ truy cập secret store.
5. **Không log token**: che access token, refresh token, client secret, webhook URL và Authorization header.
6. **Không đưa token vào telemetry**: không dùng token làm metric label, trace attribute hoặc exception field.
7. **Tách môi trường**: development, staging và production có app credentials và key riêng.
8. **Audit truy cập**: ghi nhận ai hoặc service nào đọc, thay thế hoặc revoke credential.
9. **Backup có mã hóa**: bảo vệ backup database và key recovery theo cùng tiêu chuẩn.
10. **Xóa theo vòng đời**: khi installation bị gỡ, vô hiệu hóa credential và xử lý xóa/retention theo chính sách.

Không commit token vào source code, YAML cấu hình, Docker image hoặc file cấu hình được đưa vào Git. Client secret là credential cấp app; lưu nó trong secret manager và chỉ cấp cho backend OAuth service.

## 10. Cập nhật access token và refresh token như một cặp nguyên tử

Một lần refresh thành công tạo ra hai giá trị liên quan: access token mới và refresh token mới. Không cập nhật một trường rồi để trường còn lại là giá trị cũ.

Ví dụ tình huống sai:

1. Ghi access token mới vào database.
2. Process crash trước khi ghi refresh token mới.
3. Lần sau worker dùng refresh token cũ.
4. Slack từ chối vì refresh token đã được sử dụng.

Cần thay cả cặp trong cùng database transaction sau khi nhận response thành công:

~~~sql
UPDATE slack_oauth_credential
SET access_token_ciphertext = :new_access_ciphertext,
    refresh_token_ciphertext = :new_refresh_ciphertext,
    expires_at = :new_expires_at,
    token_version = token_version + 1,
    last_rotated_at = CURRENT_TIMESTAMP,
    refresh_status = 'ACTIVE',
    refresh_lease_owner = NULL,
    refresh_lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE credential_id = :credential_id
  AND token_version = :expected_version
  AND refresh_lease_owner = :worker_id;
~~~

Nếu câu lệnh cập nhật không tác động dòng nào, worker đã mất quyền sở hữu hoặc token version đã đổi. Không ghi đè credential mới bằng response cũ.

Mã hóa hai token trước khi truyền vào repository. Transaction chỉ bao quanh thao tác lưu cặp credential; không giữ transaction database mở trong lúc chờ HTTP call tới Slack.

## 11. Ngăn nhiều worker refresh cùng một refresh token

Vì refresh token là single-use, hai worker không được đồng thời gọi Slack bằng cùng một refresh token.

Một cách triển khai là distributed lock theo credential:

~~~text
lock key:
slack-token-refresh:{credential_id}
~~~

Quy trình:

1. Worker tới hạn đọc credential và `token_version`.
2. Worker lấy lock có lease cho `credential_id`.
3. Sau khi lấy lock, đọc lại credential mới nhất.
4. Nếu token đã được worker khác refresh và còn đủ hạn, kết thúc.
5. Nếu vẫn cần refresh, gửi đúng refresh token hiện tại tới Slack.
6. Kiểm tra response.
7. Lưu cặp token mới bằng compare-and-set theo `token_version` và `lease_owner`.
8. Xóa cache client/token cũ.
9. Giải phóng lock.

Lock cần có thời hạn và ownership token; nếu request có thể lâu, cần gia hạn lease. Không dùng lock vô thời hạn khiến toàn bộ installation bị kẹt khi worker chết.

Có thể dùng database advisory lock, Redis lock có fencing/lease hoặc một scheduler chỉ định một worker sở hữu mỗi credential. Cách cụ thể phụ thuộc hạ tầng, nhưng nguyên tắc là chỉ một lần refresh đang diễn ra cho một credential version.

Không dùng `synchronized` hoặc `ReentrantLock` làm bảo vệ duy nhất khi ứng dụng chạy nhiều pod; khóa trong JVM không đồng bộ giữa các instance.

## 12. Xử lý lỗi khi refresh

Không phải lỗi nào cũng có cùng hành động.

| Tình huống | Hành động |
|---|---|
| OAuth response `ok: true` và đủ token mới | Mã hóa, lưu cặp token mới, tăng version |
| Slack HTTP 429 | Tôn trọng `Retry-After`, lên lịch lại trước expiry nếu còn kịp |
| Slack HTTP 5xx hoặc lỗi mạng xác định chưa gửi request | Retry có backoff và jitter |
| Timeout, không rõ Slack đã xử lý refresh hay chưa | Đánh dấu trạng thái không xác định; không lặp mù quáng với refresh token cũ |
| Refresh token bị thu hồi hoặc không hợp lệ | Đánh dấu cần cài đặt/ủy quyền lại |
| Client ID/secret sai | Dừng retry liên tục; cảnh báo cấu hình OAuth |
| Database không lưu được cặp token mới | Giữ credential ở trạng thái cần đối soát, không coi refresh hoàn tất |
| Installation đã bị gỡ | Vô hiệu hóa credential và dừng gửi |

Một trường hợp khó là Slack đã đổi refresh token thành công nhưng ứng dụng mất response hoặc database không lưu được response. Refresh token cũ có thể đã bị thu hồi sau grace period; ứng dụng không thể tự suy ra refresh token mới.

Không thể bảo đảm exactly-once giữa Slack OAuth API và database vì chúng không nằm trong cùng transaction phân tán. Hãy:

- Giữ log audit không chứa secret cho từng `credential_id` và `token_version`.
- Ghi trạng thái `REFRESH_UNKNOWN` nếu không xác định được kết quả.
- Kiểm tra lại credential đã lưu và tình trạng installation.
- Nếu token mới không thể khôi phục an toàn, yêu cầu cài đặt/ủy quyền lại.
- Không tiếp tục retry vô hạn bằng refresh token cũ.

## 13. Ví dụ refresh client bằng Spring WebClient

Có thể gọi Slack OAuth API qua `WebClient`. Ví dụ dưới đây dùng form body; client ID và client secret được inject từ secret configuration của backend.

DTO response:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public record SlackRefreshResponse(
    boolean ok,
    @JsonProperty("access_token") String accessToken,
    @JsonProperty("refresh_token") String refreshToken,
    @JsonProperty("expires_in") Long expiresIn,
    @JsonProperty("token_type") String tokenType,
    String scope,
    String error,
    @JsonProperty("app_id") String appId
) {}
~~~

OAuth client:

~~~java
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;

public class SlackOAuthClient {
    private final WebClient webClient;
    private final String clientId;
    private final String clientSecret;

    public SlackOAuthClient(
            WebClient.Builder builder,
            String clientId,
            String clientSecret
    ) {
        this.webClient = builder
            .baseUrl("https://slack.com")
            .build();
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public SlackRefreshResponse refresh(String refreshToken) {
        var form = new LinkedMultiValueMap<String, String>();
        form.add("client_id", clientId);
        form.add("client_secret", clientSecret);
        form.add("grant_type", "refresh_token");
        form.add("refresh_token", refreshToken);

        return webClient.post()
            .uri("/api/oauth.v2.access")
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(BodyInserters.fromFormData(form))
            .retrieve()
            .bodyToMono(SlackRefreshResponse.class)
            .block();
    }
}
~~~

Đây là ví dụ tối giản. Trong production, thêm timeout, xử lý HTTP 429/5xx, kiểm tra response null, `ok`, `expiresIn`, `tokenType` và lỗi JSON. Không log form body hoặc exception chứa request/response có token.

Một response `ok: false` vẫn có thể được deserialize thành DTO. Service gọi phải kiểm tra `ok` trước khi thay đổi credential:

~~~java
SlackRefreshResponse response = oauthClient.refresh(currentRefreshToken);

if (response == null
        || !response.ok()
        || response.accessToken() == null
        || response.refreshToken() == null
        || response.expiresIn() == null
        || response.expiresIn() <= 0) {
    throw new SlackCredentialRefreshException(
        "Slack credential refresh was not successful"
    );
}
~~~

Exception production chỉ nên chứa mã lỗi đã làm sạch, không gắn token hoặc response body nguyên vẹn.

## 14. Tổ chức refresh coordinator trong Java/Spring

Refresh coordinator điều phối lock, kiểm tra expiry, gọi OAuth client và lưu cặp token mới. Sender không nên tự refresh theo cách riêng ở mỗi request.

Pseudocode:

~~~java
public void refreshIfDue(UUID credentialId) {
    try (var lease = lockManager.acquire(
            "slack-token-refresh:" + credentialId)) {

        Credential current = repository.findById(credentialId)
            .orElseThrow();

        Instant now = clock.instant();
        if (current.expiresAt().isAfter(
                now.plus(refreshWindow))) {
            return;
        }

        SlackRefreshResponse response =
            oauthClient.refresh(decrypt(current.refreshTokenCiphertext()));

        validateResponse(response, current.tokenType());

        Instant expiresAt = clock.instant()
            .plusSeconds(response.expiresIn());

        repository.replaceCredentialPair(
            current.credentialId(),
            current.tokenVersion(),
            lease.ownerToken(),
            encrypt(response.accessToken()),
            encrypt(response.refreshToken()),
            expiresAt
        );

        tokenCache.evict(current.credentialId());
    }
}
~~~

Các thành phần `Credential`, `lockManager`, `repository`, `refreshWindow`, `validateResponse`, `encrypt`, `decrypt` và `tokenCache` là thành phần do ứng dụng định nghĩa. Pseudocode thể hiện thứ tự xử lý; cần bảo đảm lock có lease, repository dùng compare-and-set và response được kiểm tra đúng installation/token type.

Không giữ transaction database xuyên suốt `oauthClient.refresh`. Chỉ mở transaction ngắn trong `replaceCredentialPair`. Nếu lưu cặp mới thất bại, không trả trạng thái refresh thành công cho caller.

### 14.1. Cache token và SDK client

Nếu sender cache `MethodsClient` hoặc authorization header, cần cập nhật cache sau khi token rotation hoàn tất. Cache nên liên kết với `credential_id` và `token_version`; khi version thay đổi, client cũ phải được thay thế hoặc token provider phải đọc token mới.

Không để nhiều instance cache access token cũ tới sau `expires_at`. Có thể cache trong thời gian ngắn nhưng phải kiểm tra expiry và version trước khi dùng.

Không dùng một `MethodsClient` có token cố định cho tất cả installation. Chọn client/token provider theo installation đã resolve.

## 15. Bolt for Java và tự quản lý OAuth

Nếu ứng dụng dùng Bolt for Java với OAuth và InstallationStore phù hợp, framework có hỗ trợ token rotation ở các phiên bản hỗ trợ. Đây có thể là lựa chọn thuận tiện vì framework tích hợp quá trình refresh với installation lifecycle.

Dù dùng Bolt hay tự gọi Java Slack SDK:

- Dùng installation store bền vững cho production.
- Xác minh version Bolt/SDK đang dùng có hỗ trợ token rotation.
- Kiểm tra installation store thực sự lưu access token, refresh token và expiry mới.
- Không giả định store trong memory đủ cho nhiều pod hoặc restart.
- Kiểm thử refresh qua ít nhất hai chu kỳ để phát hiện việc vô tình dùng lại refresh token cũ.

Nếu ứng dụng chỉ dùng Java Slack SDK Web API client mà không dùng Bolt OAuth lifecycle, cần tự quản lý refresh coordinator và installation store như các mục trên.

Không để cả Bolt và custom scheduler cùng refresh một credential nếu chưa xác định rõ thành phần nào là chủ sở hữu. Hai cơ chế đồng thời có thể tiêu thụ cùng một refresh token.

## 16. OAuth installation cho nhiều workspace

Một Slack app phân phối tới nhiều workspace cần lưu từng installation sau khi OAuth callback thành công.

Luồng cài đặt khái quát:

~~~text
Admin chọn Add to Slack
        |
        v
App tạo OAuth URL + state
        |
        v
Slack authorize scopes
        |
        v
Redirect về callback với code + state
        |
        v
Backend xác minh state
        |
        v
oauth.v2.access (authorization code)
        |
        v
Nhận installation + token data
        |
        v
Lưu theo enterprise/team installation
        |
        v
Bắt đầu token refresh lifecycle
~~~

Các bước cần bảo vệ:

- Tạo `state` ngẫu nhiên, khó đoán và gắn với phiên cài đặt.
- Xác minh `state` ở callback để chống CSRF.
- Dùng redirect URI đã đăng ký.
- Giữ `client_secret` ở backend; không gửi secret tới browser.
- Chỉ yêu cầu bot scopes và user scopes cần thiết.
- Lưu installation theo `enterprise_id`, `team_id`, `is_enterprise_install` và `app_id`.
- Lưu bot token và user token thành credential riêng nếu response có cả hai.
- Không coi OAuth callback là thành công cho tới khi dữ liệu installation và credential đã được lưu bền vững.

`oauth.v2.access` có hai ngữ cảnh khác nhau: đổi authorization code trong bước cài đặt ban đầu và refresh credential bằng `grant_type=refresh_token`. Không nhầm hai luồng này.

### 16.1. PKCE và thời hạn refresh token

PKCE là một lớp bảo vệ cho OAuth authorization code flow, đặc biệt hữu ích với public client. PKCE không đồng nghĩa với token rotation và không thay thế việc lưu refresh token an toàn.

Nếu bật PKCE và dùng custom URI scheme redirect cho ứng dụng desktop/mobile, Slack sẽ cấp rotating token ngay cả khi app setting token rotation chưa bật. Trong trường hợp này, refresh token có thời hạn 30 ngày; không giả định refresh token tồn tại vô thời hạn. Việc bật PKCE là thay đổi một chiều theo cấu hình Slack, vì vậy cần kiểm thử callback, code verifier và vòng đời refresh trước khi bật production.

Với backend Java/Spring dùng HTTPS redirect URI và client secret, giữ client secret ở server. Nếu có public client, không nhúng client secret vào ứng dụng desktop/mobile; dùng PKCE theo hướng dẫn Slack và lưu refresh token theo cơ chế bảo vệ phù hợp với nền tảng.

## 17. User token cần được refresh theo từng người dùng

Nếu app dùng user token, một installation có thể có nhiều user authorization. Mỗi user token có scope, access token, refresh token và expiry riêng.

Ví dụ:

~~~text
Workspace T012
  |
  +--> Bot credential
  |
  +--> User U100 credential
  |
  +--> User U200 credential
  |
  +--> User U300 credential
~~~

Khi refresh user token:

- Chọn credential theo `installation_id + user_id`.
- Dùng refresh token của đúng user.
- Kiểm tra response có `token_type = user`.
- Lưu cặp token mới và expiry vào đúng record.
- Không ghi đè bot credential của installation.
- Nếu người dùng thu hồi quyền, đánh dấu user credential không còn hoạt động.

Với chức năng thông báo channel thông thường, không nên lấy user token chỉ vì user đó là người đã cài app. Dùng bot token giúp app gửi thông báo theo danh tính bot và không phụ thuộc vòng đời tài khoản cá nhân của người cài.

## 18. App-level token và Socket Mode

Nếu dùng Socket Mode, app cần app-level token có scope phù hợp như `connections:write`. App-level token không đại diện một workspace và không được dùng để gửi message tới channel.

Nếu bật app-level token rotation:

- Lưu access token và refresh token trong app credential store theo `app_id`.
- Refresh bằng `oauth.v2.access` với `grant_type=refresh_token`.
- Cập nhật cặp token mới như một đơn vị.
- Quản lý thời điểm thay app-level token và vòng đời WebSocket connection.
- Không làm mất connection đang hoạt động khi thay token; tận dụng chính sách token overlap của Slack và xác minh hành vi của client.

Nếu ứng dụng chỉ gửi thông báo bằng Web API và không dùng Socket Mode, không cần tạo app-level token chỉ để gọi `chat.postMessage`.

## 19. Revoke, uninstall và cài đặt lại

Cần phân biệt revoke một token với uninstall app.

- `auth.revoke` có thể thu hồi một token. Với app đã bật token rotation, Slack cho phép revoke riêng một rotating token mà không nhất thiết xóa toàn bộ installation.
- `apps.uninstall` gỡ app khỏi workspace/organization và thu hồi các token liên quan tới installation.
- Khi user tự gỡ quyền hoặc workspace admin uninstall app, ứng dụng phải cập nhật trạng thái installation và dừng gửi qua credential đó.
- Nếu refresh token bị thu hồi hoặc installation không còn tồn tại, không tiếp tục retry vô hạn; yêu cầu quy trình OAuth cài đặt lại.

Khi uninstall:

1. Đánh dấu installation là `REVOKED` hoặc `UNINSTALLED`.
2. Ngừng claim notification job cho installation đó.
3. Vô hiệu hóa bot/user credentials liên quan.
4. Xóa cache token/client.
5. Xử lý Incoming Webhook URL và routing destination theo retention policy.
6. Lưu audit event không chứa token.
7. Nếu người dùng cài lại, tạo hoặc cập nhật installation record và lưu credential mới.

Không dùng một credential của workspace khác để thay thế installation đã bị gỡ.

## 20. Kiểm thử token rotation

Cần kiểm thử cả logic token lifecycle và hành vi khi Slack hoặc database gặp lỗi.

| Tình huống | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Refresh thành công | Response có access/refresh mới và expires_in | Lưu cả cặp, tăng version |
| Refresh token cũ được dùng lại | Token đã được rotate | Không dùng lại token cũ; xử lý lỗi theo policy |
| Hai worker cùng refresh | Cùng credential_id và token_version | Chỉ một worker được gọi OAuth |
| Access token còn đủ hạn | Chạy scheduler sớm | Không refresh |
| Access token sắp hết hạn | now vượt refresh threshold | Lên lịch/tiến hành refresh |
| HTTP 429 | OAuth API trả Retry-After | Retry đúng thời điểm |
| HTTP 5xx | Slack tạm thời lỗi | Backoff và giữ trạng thái an toàn |
| Timeout không rõ kết quả | Request có thể đã được Slack xử lý | Đánh dấu trạng thái cần đối soát |
| Database write thất bại | Slack đã trả token mới | Không dùng cặp cũ như thể refresh chưa xảy ra |
| Workspace A và B | Hai installation cùng app | Mỗi workspace dùng credential riêng |
| User token và bot token | Cùng installation | Refresh và lưu đúng loại/principal |
| Enterprise installation | team_id có thể vắng mặt | Resolve bằng enterprise installation key |
| Uninstall | Installation bị gỡ | Dừng gửi và vô hiệu hóa credential |
| Reinstall | Workspace cài lại app | Lưu installation/credential mới |
| Token rotation migration | Dùng long-lived token | Exchange một lần, xác minh token mới |
| Bolt installation store | Restart app sau refresh | Token mới vẫn tồn tại sau restart |

Dùng `Clock.fixed` để test expiry và refresh margin. Mock OAuth endpoint để kiểm tra request form, response `ok: false`, HTTP 429, timeout và response thiếu field. Không dùng token production trong unit test hoặc fixture.

Với integration test, dùng workspace thử nghiệm và token riêng. Không in token ra console khi test thất bại.

## 21. Metrics và vận hành

Theo dõi vòng đời credential để phát hiện installation sắp mất khả năng gửi thông báo.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| `slack_oauth_credentials_active` | Số credential đang hoạt động |
| `slack_oauth_token_expiry_seconds` | Thời gian còn lại trước expiry |
| `slack_oauth_refresh_attempt_total` | Tổng số lần thử refresh |
| `slack_oauth_refresh_success_total` | Tổng số lần refresh thành công |
| `slack_oauth_refresh_failure_total` | Tổng số lần refresh thất bại |
| `slack_oauth_refresh_lock_contention_total` | Số lần worker tranh lock |
| `slack_oauth_refresh_unknown_total` | Số credential có kết quả refresh chưa xác định |
| `slack_oauth_reauthorization_required` | Số installation cần cài đặt/ủy quyền lại |

Không dùng `team_id`, `user_id`, token hoặc webhook URL làm metric label có cardinality cao hoặc chứa thông tin nhạy cảm. Dùng metric tổng hợp theo token type và trạng thái; log chi tiết dùng ID đã được kiểm soát.

Cảnh báo khi:

- Credential còn ít thời gian nhưng chưa có refresh attempt.
- Refresh thất bại liên tiếp.
- Installation chuyển sang `REAUTH_REQUIRED`.
- Số `REFRESH_UNKNOWN` tăng.
- Một credential bị refresh nhiều lần bất thường.
- Một workspace không còn credential hợp lệ nhưng vẫn có notification job chờ.

## 22. Các lỗi thiết kế thường gặp

| Cách làm | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ lưu access token | Không thể tự refresh khi token hết hạn | Lưu refresh token mới sau mỗi lần refresh |
| Dùng refresh token cũ nhiều lần | Slack từ chối lần refresh tiếp theo | Thay refresh token sau mỗi response thành công |
| Refresh đúng lúc token hết hạn | Request nghiệp vụ có thể thất bại trong lúc refresh | Refresh trước expiry với margin |
| Nhiều worker cùng refresh | Một worker tiêu thụ token, worker khác thất bại | Single-flight lock theo credential |
| Lưu access và refresh token riêng rẽ | Có thể tạo cặp token không đồng bộ sau crash | Cập nhật cặp trong một transaction |
| Lưu token plaintext | Rò rỉ database làm lộ credential | Mã hóa bằng KMS/envelope encryption |
| Dùng một bot token cho mọi workspace | Gửi sai workspace hoặc lỗi auth | Resolve installation trước khi lấy token |
| Dùng user token cho mọi thông báo | Phụ thuộc tài khoản cá nhân | Ưu tiên bot token khi phù hợp |
| Dùng app-level token để post message | Sai loại credential/API | Dùng bot token cho Web API message |
| Dùng OAuth refresh cho webhook URL | Sai vòng đời credential | Quản lý webhook URL như secret destination riêng |
| Refresh quá thường xuyên | Có thể vượt giới hạn hai access token hoạt động | Chỉ refresh theo expiry và margin |
| Bỏ qua expires_in | Tính sai thời điểm hết hạn | Tính từ response thực tế |
| Không xử lý uninstall | Tiếp tục gửi bằng installation đã bị gỡ | Vô hiệu hóa credential và routing |
| Log request OAuth đầy đủ | Lộ client secret và refresh token | Redact body, header và exception |

## 23. Checklist trước khi bật rotation trên production

- [ ] Đã phân loại bot, user, app-level token và webhook URL.
- [ ] Đã xác định từng installation theo app/workspace/Enterprise.
- [ ] Có installation store bền vững.
- [ ] Lưu access token và refresh token dưới dạng mã hóa.
- [ ] Lưu token type, scopes, expires_at và token_version.
- [ ] Client secret được lưu trong secret manager.
- [ ] Đã triển khai refresh worker trước khi bật rotation.
- [ ] Có refresh margin và jitter.
- [ ] Có lock/lease để ngăn refresh đồng thời.
- [ ] Lưu cặp token mới trong cùng transaction.
- [ ] Cache SDK client được làm mới sau token rotation.
- [ ] Có xử lý 429, 5xx, timeout và invalid/revoked refresh token.
- [ ] Có quy trình xử lý REFRESH_UNKNOWN và yêu cầu reauthorization.
- [ ] Đã test oauth.v2.exchange cho token dài hạn hiện có.
- [ ] Đã test ít nhất hai chu kỳ refresh liên tiếp.
- [ ] Đã test nhiều workspace và user token riêng biệt.
- [ ] Đã xác minh app-level token nếu dùng Socket Mode.
- [ ] Không log hoặc commit bất kỳ credential nào.
- [ ] Đã kiểm thử uninstall và reinstall.
- [ ] Đã có alert cho expiry, refresh failure và reauthorization required.

## 24. Nguyên tắc áp dụng

Mỗi Slack installation phải có credential riêng theo workspace hoặc Enterprise; user token còn cần định danh người dùng, còn app-level token thuộc phạm vi app. Với token rotation, access token hết hạn sau 12 giờ theo cấu hình Slack hiện hành và refresh token chỉ dùng một lần. Mỗi lần refresh phải lưu access token mới, refresh token mới và expiry như một cặp nguyên tử.

Lên lịch refresh trước hạn dựa trên `expires_in`, khóa refresh theo credential để nhiều worker không tiêu thụ cùng một refresh token, mã hóa token khi lưu và không ghi secret vào log. Khi response hoặc database write không rõ kết quả, không retry mù quáng bằng refresh token cũ; cần đối soát hoặc yêu cầu cài đặt lại nếu không thể khôi phục credential mới.

Tách vòng đời OAuth khỏi Incoming Webhook URL. Dùng bot token cho thông báo theo installation khi phù hợp, user token chỉ khi cần quyền của người dùng, và app-level token cho API cấp app như Socket Mode. Thiết kế này giúp ứng dụng gửi thông báo liên tục qua nhiều workspace mà không phụ thuộc vào một token dài hạn hoặc một installation duy nhất.

## 25. Tài liệu tham khảo chính thức

- [Using token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack OAuth v2 access](https://docs.slack.dev/reference/methods/oauth.v2.access/)
- [Slack OAuth v2 exchange](https://docs.slack.dev/reference/methods/oauth.v2.exchange/)
- [Slack token types](https://docs.slack.dev/authentication/tokens/)
- [Installing with OAuth](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Using PKCE](https://docs.slack.dev/authentication/using-pkce/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
- [Bolt for Java app distribution and OAuth](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)
- [Slack security best practices](https://docs.slack.dev/concepts/security/)
