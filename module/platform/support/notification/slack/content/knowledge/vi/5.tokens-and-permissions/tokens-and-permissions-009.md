# Token bị thu hồi, hết hạn hoặc mất hiệu lực sau thay đổi cài đặt

Khi ứng dụng Java/Spring không còn gửi được thông báo Slack, nguyên nhân có thể nằm ở token đã hết hạn, bị thu hồi, không còn đúng quyền hoặc không còn gắn với installation đang hoạt động. Các trường hợp này có biểu hiện gần giống nhau nhưng cách khắc phục khác nhau. Retry liên tục một token đã bị thu hồi chỉ làm tăng lỗi và có thể khiến hàng đợi thông báo bị nghẽn.

Trong module `SUPPORT_NOTIFICATION_SLACK`, backend có thể gửi thông báo bằng Incoming Webhooks hoặc Slack Web API qua bot token. Bài này tập trung vào vòng đời credential: nhận biết token mất hiệu lực, xử lý token rotation, phản ứng khi app bị gỡ hoặc quyền thay đổi, xác minh lại installation và khôi phục gửi thông báo an toàn. Cần phân biệt bot token, user token, Incoming Webhook URL, OAuth client secret và Signing Secret vì chúng phục vụ các mục đích khác nhau và không thể thay thế nhau.

## 1. Phân biệt hết hạn, thu hồi và mất quyền

Một credential không còn dùng được không phải lúc nào cũng có nghĩa là token đã hết hạn. Hãy phân loại theo nguyên nhân trước khi quyết định refresh, cài đặt lại app hay sửa cấu hình.

| Trạng thái | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Access token hết hạn | App bật token rotation và thời hạn token đã kết thúc | Dùng refresh token theo OAuth flow của Slack, lưu token mới rồi thử lại một lần |
| Token bị thu hồi | Người dùng hoặc admin thu hồi quyền, app bị gỡ khỏi workspace, hoặc token bị revoke | Đánh dấu installation cần ủy quyền lại; không retry bằng token cũ |
| Thiếu scope | API cần scope chưa được workspace cấp cho đúng loại token | Bổ sung scope cần thiết, yêu cầu cài đặt lại/ủy quyền lại, sau đó cập nhật installation |
| Không có quyền với channel | Bot chưa được mời vào channel, channel đã lưu trữ hoặc chính sách workspace chặn thao tác | Kiểm tra channel ID, membership và chính sách; không refresh token để chữa lỗi này |
| Token không đúng loại | Gọi API bằng user token trong khi luồng yêu cầu bot token hoặc ngược lại | Chọn đúng token và kiểm tra scope tương ứng |
| Credential cấu hình sai | Secret bị cắt, copy nhầm môi trường, dùng token của workspace khác hoặc cấu hình cũ | Đối chiếu installation và secret store, cập nhật cấu hình chính xác |

Hãy giữ riêng ba khái niệm:

- **Authentication:** Slack có nhận diện credential và xác định được danh tính token hay không.
- **Authorization:** token có scope cần thiết và installation có quyền với tài nguyên đích hay không.
- **Membership:** bot hoặc người dùng có quyền truy cập channel cụ thể hay không.

Ví dụ, bot token có thể xác thực thành công nhưng `chat.postMessage` vẫn thất bại vì bot chưa được mời vào private channel. Ngược lại, bot có mặt trong channel nhưng token đã bị revoke thì membership không giúp request thành công.

## 2. Các credential trong Slack có vòng đời khác nhau

| Credential | Dùng để làm gì? | Khi mất hiệu lực |
|---|---|---|
| Bot access token | Gọi Web API dưới danh tính bot, ví dụ `chat.postMessage` | Refresh nếu token rotation đang bật và refresh token còn hợp lệ; nếu bị revoke thì cần cài đặt/ủy quyền lại |
| User access token | Gọi API dưới danh tính người dùng đã ủy quyền | Phụ thuộc người dùng, quyền và cấu hình token; có thể phải yêu cầu người dùng ủy quyền lại |
| Refresh token | Đổi access token mới khi bật token rotation | Nếu hết hạn, bị revoke hoặc đã bị thay thế thì phải thực hiện lại quy trình ủy quyền phù hợp |
| Incoming Webhook URL | Gửi message tới channel đã được liên kết | Không có refresh flow như OAuth access token; tạo/ủy quyền webhook mới và thay secret |
| OAuth client secret | Đổi authorization code hoặc refresh token ở backend | Nếu xoay vòng hoặc cấu hình sai, OAuth exchange/refresh thất bại; cập nhật secret ứng dụng |
| Slack Signing Secret | Xác minh request gửi từ Slack tới endpoint | Nếu thay đổi, cập nhật secret xác minh webhook/event; nó không thay thế bot token và không cấp quyền gọi Web API |

Không lưu tất cả credential vào một trường chung như `SLACK_TOKEN`. Hãy lưu theo loại, workspace/enterprise và mục đích sử dụng. Điều này giúp tránh dùng nhầm refresh token cho bot token, user token cho thao tác của bot hoặc Signing Secret cho lời gọi API.

## 3. Token rotation và thời hạn access token

Slack hỗ trợ token rotation cho các app và installation được cấu hình theo cơ chế này. Khi bật rotation, access token có thời hạn và Slack cấp refresh token để backend lấy access token mới. Phản hồi OAuth có thông tin thời hạn như `expires_in`; ứng dụng cần dựa vào giá trị Slack trả về thay vì tự giả định một thời gian cố định.

Quy trình tổng quát:

1. Backend nhận access token và refresh token khi hoàn tất OAuth hoặc lần refresh trước.
2. Lưu cả hai token an toàn cùng thời điểm hết hạn của access token và installation tương ứng.
3. Trước khi access token hết hạn, một tiến trình được điều phối thực hiện refresh bằng OAuth endpoint của Slack.
4. Khi Slack trả thành công, lưu access token mới, refresh token mới và thời hạn mới như một cập nhật nhất quán.
5. Những lời gọi API tiếp theo sử dụng access token mới.

```mermaid
sequenceDiagram
    participant Worker as Spring worker
    participant Store as Installation store
    participant Slack as Slack OAuth
    Worker->>Store: Đọc access token và expires_at
    alt Access token còn hiệu lực
        Store-->>Worker: Trả token hiện tại
    else Sắp hết hạn hoặc đã hết hạn
        Store-->>Worker: Refresh token hiện tại
        Worker->>Slack: oauth.v2.access với grant_type=refresh_token
        Slack-->>Worker: Access token mới, refresh token mới, expires_in
        Worker->>Store: Lưu cặp token mới nhất một cách nguyên tử
        Store-->>Worker: Xác nhận cập nhật
    end
    Worker->>Slack: Gọi Web API bằng access token hợp lệ
```

Refresh token cũng là bí mật có quyền cấp token mới. Bảo vệ nó ở mức tương đương access token. Khi Slack cấp refresh token mới, hãy cập nhật token mới ngay sau khi refresh thành công. Không tiếp tục dùng refresh token cũ nếu Slack đã xoay vòng nó.

### Tránh hai worker refresh cùng lúc

Nếu hai worker cùng thấy một access token sắp hết hạn và cùng dùng một refresh token, một request có thể thành công trong khi request còn lại thất bại vì refresh token đã được thay thế. Hệ thống có thể vô tình ghi đè token mới bằng kết quả cũ hoặc đánh dấu installation lỗi dù lần refresh đầu đã thành công.

Hãy dùng một cơ chế đồng bộ theo installation, chẳng hạn distributed lock, optimistic version hoặc cập nhật có điều kiện trong database. Chỉ một worker được refresh tại một thời điểm. Khi lưu kết quả, cập nhật access token, refresh token, `expires_at` và version trong cùng một giao dịch. Worker khác cần đọc lại bản ghi mới nhất trước khi quyết định refresh.

### Refresh sớm và giới hạn retry

Không đợi đến đúng thời điểm hết hạn mới refresh. Đặt ngưỡng refresh sớm có tính đến độ trễ mạng và thời gian xử lý, nhưng tránh refresh quá thường xuyên. Dùng `expires_in` từ Slack để tính `expires_at` theo thời gian server; có thể trừ một khoảng đệm cấu hình được để tránh gửi token sát thời điểm hết hạn.

Nếu refresh thất bại do lỗi mạng tạm thời, retry có giới hạn với backoff và jitter. Nếu Slack cho biết refresh token không hợp lệ, đã bị thu hồi hoặc installation không còn được ủy quyền, chuyển sang trạng thái cần cài đặt lại. Không retry vô hạn cùng một refresh token.

## 4. Refresh token bằng OAuth v2 trong Spring

Khi bật token rotation, backend gọi OAuth v2 access endpoint với `grant_type=refresh_token`, refresh token hiện tại, client ID và client secret. Client secret và refresh token chỉ được gửi từ backend qua HTTPS.

Ví dụ rút gọn với `WebClient`:

```java
@Service
public class SlackOAuthRefreshClient {
    private final WebClient webClient;
    private final String clientId;
    private final String clientSecret;

    public SlackOAuthRefreshClient(
            WebClient.Builder builder,
            @Value("${integrations.slack.client-id}") String clientId,
            @Value("${integrations.slack.client-secret}") String clientSecret) {
        this.webClient = builder.baseUrl("https://slack.com").build();
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public Mono<SlackRefreshResponse> refresh(String refreshToken) {
        return webClient.post()
                .uri("/api/oauth.v2.access")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(BodyInserters.fromFormData("grant_type", "refresh_token")
                        .with("refresh_token", refreshToken)
                        .with("client_id", clientId)
                        .with("client_secret", clientSecret))
                .retrieve()
                .bodyToMono(SlackRefreshResponse.class)
                .flatMap(response -> response.ok()
                        ? Mono.just(response)
                        : Mono.error(new SlackOAuthException(response.error())));
    }
}
```

`SlackRefreshResponse` và `SlackOAuthException` là kiểu dữ liệu nội bộ minh họa. DTO cần ánh xạ các trường phản hồi thực tế như `ok`, `access_token`, `refresh_token`, `expires_in`, `scope` và `token_type`; cần kiểm tra `ok` và sự hiện diện của các trường bắt buộc trước khi lưu. Trong mã production, cũng cần xử lý HTTP error, timeout, lỗi parse response và không đưa body chứa credential vào log.

Sau khi refresh thành công, cập nhật cặp token mới trong installation store. Không chỉ thay access token rồi bỏ qua refresh token mới. Nếu ứng dụng phục vụ nhiều workspace, chọn đúng refresh token bằng khóa installation như `team_id` hoặc định danh enterprise phù hợp; tuyệt đối không dùng token của workspace này cho workspace khác.

## 5. Xác minh token và phân loại lỗi API

Khi có nghi ngờ token không còn hiệu lực, có thể gọi `auth.test` bằng đúng token cần kiểm tra. Phản hồi thành công giúp xác nhận token có thể được Slack nhận diện và cung cấp thông tin danh tính như workspace hoặc user/bot tương ứng. `auth.test` không chứng minh token có đủ scope cho mọi phương thức, bot có mặt trong mọi channel hay một thao tác nghiệp vụ cụ thể sẽ thành công.

Ví dụ với Slack Java SDK:

```java
MethodsClient methods = Slack.getInstance().methods(botAccessToken);
AuthTestResponse response = methods.authTest();

if (!response.isOk()) {
    String error = response.getError();
    // Phân loại lỗi và cập nhật trạng thái installation ở lớp quản lý token.
    throw new SlackAuthenticationException(error);
}

String teamId = response.getTeamId();
String botUserId = response.getUserId();
```

Đoạn mã là ví dụ kiểm tra token; các import và kiểu response cần dùng theo phiên bản Slack Java SDK đang được dự án quản lý. Không ghi `botAccessToken` ra log. Có thể chạy kiểm tra khi khởi động worker, khi phát hiện lỗi xác thực hoặc trong health check có giới hạn tần suất; không cần gọi `auth.test` trước từng message nếu điều đó làm tăng tải.

Slack Web API có thể trả lỗi nghiệp vụ trong JSON với `ok: false` và trường `error`, kể cả khi tầng HTTP không thể hiện đầy đủ nguyên nhân. Vì vậy, phải kiểm tra cả HTTP status và nội dung response theo SDK/client đang dùng. Không coi mọi HTTP 200 là thao tác thành công.

| Mã lỗi hoặc dấu hiệu | Cách hiểu | Hành động phù hợp |
|---|---|---|
| `invalid_auth` | Credential không được chấp nhận hoặc không hợp lệ trong ngữ cảnh request | Kiểm tra token, loại token, workspace và secret đã cấu hình; nếu đang dùng rotation thì kiểm tra thời hạn/refresh |
| `token_revoked` | Token đã bị thu hồi | Đánh dấu installation cần ủy quyền lại; không retry token cũ |
| `token_expired` nếu API trả mã này | Access token đã hết hạn | Thử refresh nếu installation hỗ trợ token rotation và refresh token còn hợp lệ |
| `not_authed` | Request thiếu thông tin xác thực cần thiết | Kiểm tra header/token được truyền vào client |
| `missing_scope` | Token xác thực được nhưng thiếu scope cho phương thức | Bổ sung scope đúng loại token và cài đặt lại app để được chấp thuận |
| `account_inactive` | Tài khoản liên quan không còn hoạt động hoặc bị vô hiệu hóa | Kiểm tra user token và trạng thái người dùng; chuyển sang bot token nếu nghiệp vụ không cần danh tính user |
| `channel_not_found` hoặc lỗi truy cập channel | Channel ID sai, channel không tồn tại hoặc bot không có quyền truy cập | Kiểm tra channel ID, workspace và membership |
| `ratelimited` hoặc HTTP 429 | Vượt giới hạn tần suất | Tôn trọng `Retry-After`, điều tiết queue; không đổi token để chữa rate limit |

Danh sách mã lỗi chỉ là hướng dẫn phân loại. Mã cụ thể có thể khác theo phương thức và phiên bản API. Hãy giữ nguyên error code Slack để chẩn đoán và không suy ra rằng mọi `invalid_auth` đều có thể refresh. Token bị thu hồi cần ủy quyền lại, còn token chỉ hết hạn trong cơ chế rotation có thể được refresh.

## 6. App bị gỡ, token bị revoke hoặc workspace thay đổi

Khi người dùng hoặc admin gỡ app khỏi workspace, installation không còn được ủy quyền như trước. Bot token và các quyền gắn với installation có thể bị thu hồi. Một số sự kiện như `app_uninstalled` có thể giúp backend cập nhật trạng thái installation nếu app đã cấu hình nhận sự kiện phù hợp; vẫn cần xử lý các lỗi API vì callback không phải lúc nào cũng là nguồn duy nhất để phát hiện trạng thái.

Khi nhận tín hiệu app bị gỡ hoặc Slack xác nhận token đã bị revoke:

1. Đánh dấu installation là `UNINSTALLED` hoặc `REAUTH_REQUIRED` trong cơ sở dữ liệu.
2. Ngừng dùng token cũ và dừng retry các message đang chờ bằng credential đó.
3. Giữ lại metadata cần thiết để quản trị viên biết workspace nào cần cài lại; không giữ token bị thu hồi để tiếp tục thử.
4. Thông báo cho người quản lý tích hợp theo kênh vận hành đã được phê duyệt.
5. Yêu cầu người có thẩm quyền cài đặt lại app và chấp thuận quyền cần thiết.
6. Nhận installation/token mới, xác minh workspace, scopes và bot user ID rồi chuyển trạng thái về hoạt động.
7. Chỉ phát lại các thông báo còn hợp lệ theo chính sách nghiệp vụ; tránh gửi dồn toàn bộ cảnh báo cũ gây nhiễu channel.

Nếu người dùng thu hồi một user token, chỉ luồng phụ thuộc token người dùng đó bị ảnh hưởng. Bot token của installation có thể vẫn hoạt động. Hãy lưu trạng thái và xử lý riêng theo token type, không vô hiệu hóa toàn bộ app chỉ vì một user token không còn hợp lệ.

### Khi app được cài đặt lại

Quy trình cài đặt lại có thể cấp token hoặc thông tin cài đặt mới. Hãy cập nhật installation theo workspace, không ghép token mới với metadata cũ nếu danh tính workspace hoặc bot user đã thay đổi. Kiểm tra scopes được cấp thực tế từ phản hồi OAuth; đừng giả định mọi scope đang khai báo đều đã được chấp thuận.

Nếu người cài đặt từ chối quyền mới, giữ installation ở trạng thái chưa đáp ứng tính năng mới và thông báo rõ scope còn thiếu. Không liên tục yêu cầu cài lại app khi người quản trị chưa đồng ý. Các chức năng cũ vẫn có thể hoạt động nếu quyền cũ còn hiệu lực; quyết định bật/tắt tính năng theo quyền thực tế.

## 7. Thay đổi scope hoặc cấu hình OAuth

Khi thêm scope, ví dụ từ chỉ gửi message sang đọc thông tin channel, cần cập nhật Bot Token Scopes hoặc User Token Scopes đúng loại token rồi thực hiện quy trình cài đặt lại/ủy quyền lại để workspace chấp thuận. Token cũ không tự có quyền mới chỉ vì cấu hình app đã thay đổi.

Sau khi cài đặt lại:

- Lưu danh sách scope thực tế trả về cho bot token và user token riêng biệt.
- Kiểm tra token mới bằng `auth.test` và thực hiện một API call tối thiểu phù hợp với quyền vừa thêm.
- Cập nhật cache hoặc secret reference của worker để không tiếp tục sử dụng token cũ.
- Theo dõi lỗi `missing_scope` và các lỗi quyền channel trong giai đoạn chuyển đổi.
- Chỉ bật chức năng mới sau khi installation tương ứng đã có đủ quyền.

Khi bỏ scope không còn dùng, cũng cần xác nhận trạng thái quyền sau khi cài đặt lại và rà soát các luồng phụ thuộc. Không coi việc xóa scope khỏi trang cấu hình là bằng chứng token đang chạy đã bị thu hồi quyền ngay tức thì.

Thay đổi OAuth client secret là một sự kiện riêng: nó ảnh hưởng tới việc đổi authorization code và refresh token. Khi xoay vòng client secret, triển khai secret mới theo quy trình bảo mật, kiểm tra OAuth/refresh ở môi trường thử nghiệm và tránh để các instance chạy song song với cấu hình không đồng nhất. Signing Secret dùng để xác minh request đến từ Slack; thay Signing Secret không tự thay bot token và cũng không làm token Web API có thêm quyền.

## 8. Incoming Webhook URL mất hiệu lực

Incoming Webhook URL là credential gửi message tới channel đã liên kết, không phải OAuth access token. Nó không có refresh token và không thể gọi `auth.test` để xác minh như bot token. Khi URL bị thu hồi, webhook bị xóa hoặc app bị gỡ, request gửi có thể nhận response lỗi từ Slack.

Quy trình phục hồi webhook:

1. Kiểm tra URL được lấy từ secret store đúng môi trường và không bị cắt hoặc thay bằng URL của workspace khác.
2. Kiểm tra trạng thái app và webhook trong cấu hình Slack.
3. Nếu webhook bị thu hồi hoặc không còn được cấp, yêu cầu người có quyền ủy quyền lại channel và lấy URL mới.
4. Cập nhật secret mới trong secret manager, triển khai cấu hình tới sender và kiểm thử ở channel thử nghiệm.
5. Thu hồi URL cũ nếu nó vẫn còn tồn tại và rà soát log để xác định có khả năng bị lộ.

Không thử refresh webhook URL bằng OAuth refresh token. Hai loại credential có cơ chế cấp và thu hồi khác nhau. Nếu cần chọn channel động hoặc cần kiểm tra token/scopes qua API, cân nhắc chuyển luồng gửi sang Slack Web API với bot token.

## 9. Thiết kế trạng thái installation trong ứng dụng

Để tránh mỗi service tự diễn giải lỗi theo một cách, nên quản lý vòng đời installation tập trung. Ví dụ, một bản ghi có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa | Hành vi của sender |
|---|---|---|
| `ACTIVE` | Credential còn hiệu lực và quyền cần thiết đã được xác nhận | Cho phép gửi theo chính sách |
| `REFRESH_REQUIRED` | Access token sắp hết hạn hoặc đã hết hạn nhưng refresh token còn khả năng sử dụng | Điều phối một lần refresh có khóa |
| `REFRESHING` | Một worker đang refresh installation | Worker khác chờ hoặc đọc lại bản ghi sau khi cập nhật |
| `REAUTH_REQUIRED` | Token bị revoke, refresh token không hợp lệ hoặc scope cần thiết chưa được chấp thuận | Dừng gửi và yêu cầu cài đặt/ủy quyền lại |
| `UNINSTALLED` | App đã bị gỡ khỏi workspace | Dừng mọi lời gọi bằng installation này |
| `SUSPENDED` | Tạm dừng theo chính sách vận hành hoặc quản trị | Không enqueue message mới cho tới khi được bật lại |

Tên trạng thái là thiết kế nội bộ, không phải trạng thái Slack trả về. Chuyển trạng thái cần có lý do, thời điểm, workspace, loại token và mã lỗi gần nhất. Không lưu token thô trong bản ghi audit.

Mọi service gửi thông báo nên gọi qua một lớp quản lý installation để lấy credential hiện hành. Lớp này chịu trách nhiệm chọn đúng workspace, kiểm tra trạng thái, refresh nếu được phép và phân loại lỗi. Khi token được cập nhật, cache trong các instance cần được làm mới hoặc vô hiệu hóa theo version để tránh instance khác tiếp tục dùng token cũ.

## 10. Retry đúng cách khi credential lỗi

Retry chỉ phù hợp với lỗi tạm thời. Với lỗi xác thực hoặc quyền, phải sửa nguyên nhân trước.

| Nhóm lỗi | Retry tự động? | Hành động |
|---|---|---|
| Timeout hoặc lỗi mạng tạm thời | Có giới hạn | Backoff, jitter và lưu trạng thái kết quả chưa xác định |
| HTTP 5xx | Có giới hạn | Retry theo chính sách; theo dõi tỷ lệ lỗi |
| HTTP 429 / rate limit | Có, sau thời gian chờ | Tôn trọng `Retry-After` và giới hạn tốc độ |
| Access token hết hạn, refresh token còn hợp lệ | Sau khi refresh thành công | Refresh một lần, lưu token mới rồi thử lại API một lần |
| Token bị revoke hoặc app bị gỡ | Không | Chuyển `REAUTH_REQUIRED`/`UNINSTALLED`, chờ cài đặt lại |
| `missing_scope` | Không | Bổ sung scope và xin workspace chấp thuận |
| Bot không có quyền channel | Không | Sửa membership hoặc channel mapping |
| Payload không hợp lệ | Không | Sửa formatter hoặc dữ liệu trước khi gửi lại |

Nếu request gửi message timeout, không thể chắc chắn Slack chưa đăng message. Một lần retry có thể tạo bản sao. Gắn mã sự kiện nội bộ vào bản ghi gửi, dùng queue/outbox, giới hạn số lần thử và có cách xử lý kết quả chưa xác định. Khi installation được khôi phục, chỉ phát lại message còn giá trị và có thể gộp các cảnh báo đã lỗi thời.

## 11. Bảo mật và quan sát vòng đời credential

- Lưu access token, refresh token, webhook URL, client secret và Signing Secret trong secret manager hoặc kho mã hóa; giới hạn quyền đọc theo service và môi trường.
- Không ghi token, URL webhook, refresh token hoặc client secret vào log, exception, trace, metric label hay ticket hỗ trợ.
- Ghi lại `team_id`, loại token, scope đã cấp, `expires_at`, version installation, trạng thái và error code; tránh lưu dữ liệu bí mật.
- Theo dõi số lần refresh thành công/thất bại, số installation cần ủy quyền lại, token gần hết hạn, lỗi `invalid_auth`, `token_revoked`, `missing_scope` và số message bị giữ trong queue.
- Cảnh báo trước khi nhiều installation cùng cần refresh hoặc khi một workspace chuyển sang trạng thái `UNINSTALLED`.
- Có quy trình xoay vòng và thu hồi credential khi nghi ngờ bị lộ. Sau khi thay secret, xác minh instance đang dùng giá trị mới và loại bỏ cache cũ.
- Giữ audit trail cho thao tác cài đặt, cài đặt lại, thay scope, refresh, revoke và gỡ app; chỉ lưu metadata cần thiết.

Health check nên kiểm tra trạng thái installation và có thể dùng `auth.test` với tần suất hợp lý. Không để health check gửi message thật vào channel. Một token có thể hợp lệ nhưng API gửi message vẫn thất bại do thiếu scope hoặc channel access, vì vậy cần kiểm thử chức năng riêng trong môi trường thử nghiệm.

## 12. Kiểm thử các tình huống token mất hiệu lực

Kiểm thử với mock OAuth/API client để mô phỏng các phản hồi mà không dùng token production:

- Access token còn hạn: API call thành công và không refresh thừa.
- Access token sắp hết hạn: chỉ một worker refresh installation; worker khác dùng kết quả mới.
- Refresh thành công: access token, refresh token và `expires_at` được cập nhật nhất quán.
- Refresh token không hợp lệ hoặc bị revoke: installation chuyển sang `REAUTH_REQUIRED`, không retry vô hạn.
- Hai worker refresh đồng thời: không ghi đè token mới bằng kết quả cũ.
- API trả `invalid_auth`, `token_revoked`, `missing_scope` hoặc `account_inactive`: phân loại đúng và áp dụng hành động tương ứng.
- `auth.test` thành công nhưng gửi vào channel không được phép: báo lỗi membership/quyền channel riêng.
- App bị gỡ: installation chuyển `UNINSTALLED`, sender dừng gửi và queue không phát lại bằng token cũ.
- Reinstall: lưu đúng workspace, token type, bot user ID và scopes mới; sender sử dụng version mới.
- Webhook URL bị thu hồi: không gọi OAuth refresh; yêu cầu cấp URL mới và cập nhật secret.
- Client secret hoặc Signing Secret được xoay vòng: kiểm tra riêng luồng OAuth và xác minh request đến, không nhầm với bot token.
- Log, trace và exception không chứa bất kỳ credential nào.

Sau kiểm thử giả lập, dùng workspace thử nghiệm để xác nhận cài đặt lại và gửi message tới channel test. Không kiểm tra bằng cách cố tình revoke token production hoặc gửi liên tục các message lỗi vào channel vận hành.

## 13. Runbook phục hồi khi thông báo ngừng gửi

Khi cảnh báo Slack ngừng được gửi, người trực có thể làm theo thứ tự:

1. Xác định workspace, installation, loại credential và thời điểm request bắt đầu lỗi.
2. Đọc HTTP status cùng error code Slack; kiểm tra `auth.test` nếu đang dùng Web API token.
3. Nếu access token hết hạn và rotation đang bật, refresh một lần theo cơ chế khóa installation; cập nhật cả access token lẫn refresh token.
4. Nếu token bị revoke, app bị gỡ hoặc refresh token không hợp lệ, dừng retry và yêu cầu người có thẩm quyền cài đặt/ủy quyền lại app.
5. Nếu thiếu scope, đối chiếu phương thức API, bổ sung đúng scope cho đúng token type và cài đặt lại.
6. Nếu bot không có quyền channel, kiểm tra channel ID, membership và chính sách workspace.
7. Nếu Incoming Webhook lỗi, kiểm tra trạng thái URL và cấp webhook mới khi cần; không áp dụng OAuth refresh.
8. Gửi một message kiểm thử có kiểm soát, xác nhận đúng channel và cập nhật trạng thái installation.
9. Xử lý hàng đợi còn tồn theo chính sách chống trùng và độ mới của thông báo.
10. Ghi nhận nguyên nhân gốc, credential đã thay, workspace bị ảnh hưởng và hành động khắc phục trong audit log.

## 14. Checklist trước khi vận hành

- [ ] Đã phân biệt bot token, user token, refresh token, webhook URL, client secret và Signing Secret.
- [ ] Nếu bật token rotation, đã lưu `expires_in`, `expires_at` và refresh token mới sau mỗi lần refresh.
- [ ] Có khóa hoặc cơ chế cập nhật đồng thời để tránh nhiều worker refresh cùng installation.
- [ ] Có `auth.test` hoặc kiểm tra tương đương để chẩn đoán token, nhưng không nhầm nó với kiểm tra scope/membership.
- [ ] Đã phân loại `invalid_auth`, `token_revoked`, `missing_scope`, lỗi channel và rate limit.
- [ ] Token bị revoke hoặc app bị gỡ sẽ chuyển sang trạng thái cần ủy quyền lại và dừng retry.
- [ ] Thay đổi scope có quy trình cài đặt lại và kiểm tra quyền thực tế được cấp.
- [ ] Webhook URL bị thu hồi có quy trình cấp và thay URL mới, không dùng OAuth refresh.
- [ ] Secret được bảo vệ, không xuất hiện trong log, trace hoặc thông báo lỗi.
- [ ] Queue có giới hạn retry, xử lý timeout chưa xác định và tránh phát lại cảnh báo cũ gây nhiễu.
- [ ] Đã kiểm thử refresh, revoke, reinstall, thiếu scope, mất membership và xoay vòng secret trong workspace thử nghiệm.

Một hệ thống thông báo đáng tin cậy phải biết credential đang ở trạng thái nào và chọn cách phục hồi tương ứng. Hãy refresh access token khi cơ chế rotation cho phép, yêu cầu cài đặt lại khi token hoặc installation bị thu hồi, bổ sung scope khi quyền thiếu và sửa membership khi bot không có quyền channel. Việc phân loại đúng nguyên nhân giúp ứng dụng Java/Spring phục hồi nhanh mà không tạo retry vô hạn hoặc gửi trùng thông báo.
