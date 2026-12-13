# auth.test và kiểm tra workspace, danh tính của token

## 1. Vì sao cần xác minh token trước khi gửi thông báo?

Một ứng dụng Java/Spring có thể đọc được biến môi trường chứa Slack token nhưng vẫn không gửi được thông báo. Secret có thể thuộc workspace khác, đã bị thu hồi, hết hiệu lực hoặc không phải loại credential mà đoạn mã đang sử dụng. Trong hệ thống có nhiều môi trường hoặc nhiều workspace, một token hợp lệ về mặt cú pháp vẫn có thể khiến thông báo đi nhầm nơi.

Slack cung cấp phương thức Web API `auth.test` để kiểm tra credential dạng token và trả về thông tin nhận diện của token đang được gửi. Ứng dụng có thể dùng kết quả này để xác nhận token đang đại diện cho workspace và danh tính dự kiến trước khi bắt đầu gửi cảnh báo.

Trong module `SUPPORT_NOTIFICATION_SLACK`, việc xác minh danh tính là một phần của quản lý token và quyền. Hệ thống sử dụng Incoming Webhooks, Web API, Slack SDK và Block Kit để gửi thông báo từ Java/Spring; do đó cần phân biệt bot token, user token và webhook URL, kiểm tra đúng workspace, giữ bí mật credential và kiểm thử quyền gửi ở channel đích.

`auth.test` là bước kiểm tra danh tính và khả năng xác thực. Nó không gửi message, không cấp thêm scope và không chứng minh bot đã được thêm vào một channel cụ thể. Các kiểm tra đó cần những bước riêng.

## 2. `auth.test` kiểm tra điều gì?

`auth.test` là phương thức của Slack Web API tại endpoint:

```text
https://slack.com/api/auth.test
```

Ứng dụng gửi token trong header `Authorization: Bearer ...`. Slack kiểm tra token và trả về thông tin nhận diện liên quan tới lần xác thực. Với một bot token, response thường có thông tin workspace và bot user; với user token, thông tin danh tính tương ứng với người dùng đã ủy quyền.

Các trường thường gặp gồm:

| Trường response | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `ok` | Cho biết phương thức có thành công ở cấp Slack API hay không. | Chỉ tiếp tục nếu giá trị là `true`. |
| `team_id` | ID workspace gắn với token. | So sánh với workspace ID đã cấu hình. |
| `team` | Tên workspace. | Dùng để hiển thị trong log vận hành hoặc thông tin chẩn đoán. |
| `url` | URL workspace. | Hỗ trợ nhận biết workspace trong công cụ quản trị. |
| `user_id` | ID người dùng hoặc bot user gắn với token. | Xác minh danh tính mà ứng dụng mong đợi. |
| `user` | Tên người dùng hoặc danh tính được trả về. | Thông tin hỗ trợ, không nên dùng làm khóa định danh chính. |
| `bot_id` | ID bot nếu token đại diện cho bot. | Xác nhận token đang gắn với bot dự kiến. |
| `enterprise_id` | ID tổ chức Enterprise nếu có. | Hỗ trợ đối chiếu trong môi trường Enterprise Grid. |
| `is_enterprise_install` | Cho biết app được cài theo phạm vi tổ chức nếu trường này có trong response. | Hỗ trợ chọn logic cấu hình cho installation cấp tổ chức. |

Một response minh họa đã thay bằng dữ liệu giả:

```json
{
  "ok": true,
  "url": "https://example-workspace.slack.com/",
  "team": "Example Workspace",
  "user": "notification-bot",
  "team_id": "T012AB3CDE",
  "user_id": "U012ABCDEF",
  "bot_id": "B012ABCDEF",
  "is_enterprise_install": false
}
```

Không phải mọi loại installation đều trả về mọi trường. Hãy xử lý các trường tùy chọn một cách an toàn và dựa vào loại token cùng mô hình cài đặt đã khai báo. Trong cấu hình workspace thông thường, `team_id` là giá trị quan trọng để xác nhận đích. Với một số mô hình cài đặt cấp Enterprise, cần đối chiếu thêm thông tin tổ chức và cách Slack trả về workspace context.

## 3. Phân biệt token với Incoming Webhook URL

`auth.test` kiểm tra token dùng để xác thực với Slack Web API, chẳng hạn bot token hoặc user token. Incoming Webhook URL là một credential khác, được dùng trực tiếp làm địa chỉ HTTP POST để đăng message vào channel đã liên kết.

| Credential | Dùng với | Có thể kiểm tra bằng `auth.test`? |
| --- | --- | --- |
| Bot token | Slack Web API, ví dụ `chat.postMessage` | Có. |
| User token | Slack Web API trong ngữ cảnh người dùng đã ủy quyền | Có. |
| Incoming Webhook URL | HTTP POST tới URL webhook do Slack cấp | Không. |

Không gửi webhook URL vào header Bearer của `auth.test` và không dùng bot token làm URL webhook. Nếu ứng dụng chỉ dùng Incoming Webhooks, hãy kiểm tra webhook bằng cách gửi một payload thử tới channel staging và xác minh response. Không có lý do để gọi `auth.test` bằng webhook URL.

Tiền tố token như `xoxb-` hoặc `xoxp-` có thể giúp nhận biết loại credential trong một số trường hợp, nhưng không nên dựa duy nhất vào tiền tố để quyết định luồng xử lý. Hãy khai báo loại credential rõ ràng trong cấu hình và lưu token trong secret manager.

## 4. Gọi `auth.test` bằng HTTP

Có thể dùng `curl` để kiểm tra nhanh token mà không cần gửi message:

```bash
curl --silent --show-error --request POST \
  --header "Authorization: Bearer ${SLACK_BOT_TOKEN}" \
  https://slack.com/api/auth.test
```

`SLACK_BOT_TOKEN` phải được nạp từ môi trường an toàn hoặc secret manager. Không thay biến bằng token thật trong tài liệu, lịch sử shell được chia sẻ, ticket hoặc log CI. Không đặt token trong query string vì URL có thể bị ghi lại ở proxy, log hoặc công cụ quan sát mạng.

Response thành công có `ok: true`. Ứng dụng cần đọc các trường nhận diện và so sánh với cấu hình mong đợi. HTTP status thành công không đủ để kết luận API call thành công: Slack Web API có thể trả HTTP 200 nhưng JSON chứa `ok: false` và một trường `error` mô tả nguyên nhân.

Ví dụ response lỗi có thể có dạng:

```json
{
  "ok": false,
  "error": "invalid_auth"
}
```

Các lỗi như token không hợp lệ, token bị thu hồi hoặc thiếu thông tin xác thực cần được phân loại để người vận hành kiểm tra secret và trạng thái installation. Nếu Slack trả HTTP 429, cần tôn trọng `Retry-After`; không gọi lặp liên tục để kiểm tra cùng một token.

## 5. Kiểm tra workspace và danh tính mong đợi

Không nên chỉ kiểm tra `ok: true`. Một token có thể xác thực thành công nhưng thuộc workspace staging trong khi ứng dụng đang chạy ở production. Nếu dùng token đó với channel ID của workspace khác, thao tác gửi có thể thất bại hoặc nhắm tới sai ngữ cảnh.

Hãy lưu định danh workspace mong đợi cùng cấu hình môi trường, ví dụ:

```yaml
slack:
  expected-team-id: ${SLACK_EXPECTED_TEAM_ID}
  expected-bot-id: ${SLACK_EXPECTED_BOT_ID:}
  bot-token: ${SLACK_BOT_TOKEN}
```

`team_id` nên là giá trị đối chiếu chính thay vì chỉ so sánh tên workspace. Tên workspace có thể thay đổi hoặc không duy nhất theo cách mà ứng dụng mong muốn; ID là khóa ổn định hơn. Nếu kiến trúc có nhiều workspace, hãy lưu cấu hình expected ID theo từng bộ credential.

Với bot token, có thể kiểm tra thêm `bot_id` hoặc `user_id` nếu hệ thống đã biết bot identity dự kiến. Điều này giúp phát hiện trường hợp secret bị thay nhầm bằng token của một Slack app khác trong cùng workspace. Không dùng trường `user` làm khóa chính vì tên hiển thị có thể thay đổi.

Ví dụ logic kiểm tra:

```java
if (!response.isOk()) {
    throw new SlackAuthenticationException(response.getError());
}

if (!expectedTeamId.equals(response.getTeamId())) {
    throw new SlackWorkspaceMismatchException(
        "Slack token belongs to an unexpected workspace"
    );
}

if (expectedBotId != null && !expectedBotId.isBlank()
        && !expectedBotId.equals(response.getBotId())) {
    throw new SlackIdentityMismatchException(
        "Slack token belongs to an unexpected bot"
    );
}
```

Đây là ví dụ kiểm tra sau khi đã gọi `auth.test`; cần xử lý trường hợp trường ID tùy chọn không có trong response theo loại installation đang sử dụng. Thông báo exception không nên chứa token hoặc webhook URL.

## 6. Tích hợp `auth.test` bằng Slack SDK cho Java

Trong ứng dụng Java, có thể dùng Slack SDK để gọi phương thức thay vì tự xây dựng HTTP request. Ví dụ dưới đây minh họa cách kiểm tra token lúc khởi động:

```java
public SlackIdentity verifyToken(
        String token,
        String expectedTeamId,
        String expectedBotId) throws SlackApiException, IOException {

    MethodsClient methods = Slack.getInstance().methods(token);
    AuthTestResponse response = methods.authTest(req -> req);

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack auth.test failed: " + response.getError()
        );
    }

    if (!expectedTeamId.equals(response.getTeamId())) {
        throw new IllegalStateException(
            "Slack token belongs to an unexpected workspace"
        );
    }

    if (expectedBotId != null && !expectedBotId.isBlank()
            && !expectedBotId.equals(response.getBotId())) {
        throw new IllegalStateException(
            "Slack token belongs to an unexpected bot"
        );
    }

    return new SlackIdentity(
        response.getTeamId(),
        response.getTeam(),
        response.getUserId(),
        response.getBotId()
    );
}
```

`MethodsClient`, `AuthTestResponse` và cách gọi builder có thể khác đôi chút tùy phiên bản Slack SDK. Đoạn mã tập trung vào trình tự: tạo client từ token, gọi `auth.test`, kiểm tra `ok`, đối chiếu workspace và bot identity, rồi chỉ trả về những trường nhận diện cần dùng.

Một kiểu dữ liệu nội bộ có thể lưu kết quả xác minh:

```java
public record SlackIdentity(
    String teamId,
    String teamName,
    String userId,
    String botId
) {}
```

Không lưu token trong `SlackIdentity`. Thành phần xác minh chỉ nên trả ra danh tính đã kiểm tra; credential tiếp tục được quản lý bởi secret provider hoặc một thành phần cấu hình bảo mật.

## 7. Đưa xác minh vào vòng đời ứng dụng Spring

Với một Slack integration bắt buộc cho chức năng vận hành, có thể xác minh token khi ứng dụng khởi động hoặc khi thành phần thông báo được khởi tạo. Một `ApplicationRunner` hoặc health indicator chuyên biệt có thể thực hiện kiểm tra và cập nhật trạng thái sẵn sàng.

Ví dụ phác thảo:

```java
@Component
public class SlackStartupVerifier implements ApplicationRunner {
    private final SlackTokenVerifier verifier;
    private final SlackProperties properties;

    public SlackStartupVerifier(
            SlackTokenVerifier verifier,
            SlackProperties properties) {
        this.verifier = verifier;
        this.properties = properties;
    }

    @Override
    public void run(ApplicationArguments args) {
        verifier.verify(
            properties.botToken(),
            properties.expectedTeamId(),
            properties.expectedBotId()
        );
    }
}
```

Nếu Slack là thành phần bắt buộc để ứng dụng đáp ứng yêu cầu vận hành, có thể chọn fail-fast khi token sai hoặc workspace không khớp. Nếu Slack chỉ là kênh thông báo phụ, cân nhắc để ứng dụng chính tiếp tục khởi động nhưng đánh dấu integration ở trạng thái degraded, lưu thông báo vào hàng đợi và phát cảnh báo qua một kênh giám sát khác. Quyết định này phụ thuộc vào yêu cầu sẵn sàng của sản phẩm.

Không gọi `auth.test` trước mọi message. Làm vậy vừa tăng số request, vừa không giúp kiểm tra quyền channel tốt hơn. Hãy kiểm tra khi khởi động, sau khi xoay vòng token hoặc theo chu kỳ vận hành hợp lý nếu cần phát hiện credential bị thu hồi. Việc gửi message vẫn phải xử lý lỗi vì token có thể bị thu hồi sau lần xác minh gần nhất.

## 8. `auth.test` không thay thế kiểm tra scope và channel

Một kết quả `auth.test` thành công chỉ xác nhận token được Slack chấp nhận và trả về danh tính của token. Nó không chứng minh token có scope cho mọi phương thức, bot đã tham gia channel đích hay workspace cho phép gửi tới channel đó.

| Điều cần xác minh | Cách kiểm tra phù hợp |
| --- | --- |
| Token hợp lệ và danh tính workspace | Gọi `auth.test`, kiểm tra `ok`, `team_id` và identity mong đợi. |
| Token được cấp scope cần thiết | Kiểm tra OAuth grant trong cấu hình app/workspace và thực hiện API call tương ứng trong môi trường thử nghiệm. |
| Bot có quyền gửi vào channel | Xác minh bot đã được thêm vào channel và gửi một message thử tới channel thử nghiệm. |
| Webhook URL còn hoạt động | Gửi payload thử qua chính URL webhook và kiểm tra HTTP response. |
| Gửi vào thread đúng message gốc | Dùng channel ID và `thread_ts` hợp lệ; kiểm tra response của thao tác gửi. |

Ví dụ: `auth.test` có thể trả `ok: true` nhưng `chat.postMessage` vẫn trả `missing_scope` nếu token chưa được cấp scope `chat:write`. Tương tự, token có scope phù hợp vẫn có thể nhận lỗi `not_in_channel` khi bot chưa tham gia channel. Không giải quyết những lỗi này bằng cách gọi `auth.test` lặp lại.

Với Incoming Webhooks, kiểm tra riêng bằng một message thử. Webhook URL không có danh tính token để đối chiếu bằng `auth.test`; đích channel được gắn với webhook trong quá trình tạo và ủy quyền.

## 9. Chẩn đoán lỗi xác thực và sai workspace

| Kết quả hoặc triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `invalid_auth` | Token sai, bị thu hồi, không thuộc workspace hoặc secret bị nạp nhầm. | Kiểm tra nguồn secret, workspace cài app và trạng thái token; cấp lại credential khi cần. |
| `not_authed` | Request không gửi token đúng cách hoặc header Authorization bị thiếu. | Kiểm tra cấu hình HTTP client và header Bearer; không đưa token vào URL. |
| `ok: true` nhưng `team_id` không khớp | Token thuộc workspace khác, ví dụ staging thay cho production. | Dừng gửi, sửa secret hoặc cấu hình expected ID theo đúng môi trường. |
| Workspace đúng nhưng `bot_id` không khớp | Token thuộc một bot/app khác trong cùng workspace. | Kiểm tra app installation và secret mapping; thay bằng token đúng bot. |
| `auth.test` thành công nhưng API gửi trả `missing_scope` | Token hợp lệ nhưng chưa được cấp scope cho thao tác gửi. | Kiểm tra OAuth scopes và hoàn tất quy trình cấp quyền lại nếu cần. |
| `auth.test` thành công nhưng API gửi trả `not_in_channel` | Bot chưa tham gia channel hoặc không có quyền hội thoại phù hợp. | Mời bot vào channel và kiểm tra chính sách workspace. |
| Webhook URL không gửi được | URL bị thu hồi, sai môi trường, sai channel hoặc request không đúng payload. | Kiểm tra webhook đã tạo, secret runtime và response HTTP của webhook. |
| HTTP 429 | Slack đang giới hạn tốc độ request. | Tôn trọng `Retry-After`, giới hạn retry và tránh gọi kiểm tra liên tục. |

Khi phát hiện workspace hoặc bot identity không khớp, nên chặn thao tác gửi ngay. Việc tiếp tục có thể làm cảnh báo xuất hiện trong workspace không đúng đối tượng hoặc gây rò rỉ thông tin vận hành. Ghi lại mã môi trường và ID dự kiến/thực tế theo chính sách log nội bộ, nhưng không ghi token.

## 10. Kiểm tra nhiều môi trường và nhiều workspace

Một hệ thống có thể có các bộ credential riêng cho development, staging và production. Mỗi bộ nên gắn với workspace ID dự kiến, bot identity dự kiến và mapping channel của chính workspace đó.

Ví dụ cấu hình theo môi trường:

| Môi trường | Workspace mong đợi | Credential | Đích thử nghiệm hoặc vận hành |
| --- | --- | --- | --- |
| Development | ID workspace phát triển | Bot token development | Channel sandbox. |
| Staging | ID workspace staging | Bot token staging | Channel kiểm thử thông báo. |
| Production | ID workspace production | Bot token production | Channel vận hành đã được phê duyệt. |

Không sao chép token production vào máy phát triển. Khi triển khai, ứng dụng phải xác minh token đang nạp khớp với `expected-team-id` của môi trường. Trong kiến trúc multi-workspace, mỗi installation cần một cấu hình credential và identity riêng; router phải chọn đúng bộ credential trước khi chọn channel ID.

Với Slack Enterprise Grid hoặc installation cấp tổ chức, cần xác định rõ app được cài ở phạm vi workspace hay tổ chức. Một số trường response có thể tùy chọn hoặc khác nhau theo loại installation. Hãy lưu các ID theo mô hình triển khai thực tế và tránh giả định một `team_id` duy nhất áp dụng cho mọi ngữ cảnh Enterprise.

## 11. Checklist xác minh token trước khi triển khai

- [ ] Credential được khai báo rõ là bot token, user token hay Incoming Webhook URL.
- [ ] Token Web API được nạp từ secret manager hoặc nguồn secret an toàn.
- [ ] `auth.test` trả `ok: true` với bot/user token.
- [ ] `team_id` khớp workspace ID mong đợi của môi trường.
- [ ] `bot_id` hoặc `user_id` khớp danh tính dự kiến nếu ứng dụng có cấu hình đối chiếu.
- [ ] Scope cần thiết được xác minh riêng cho API thực tế.
- [ ] Bot có quyền trong channel thử nghiệm và message thử được gửi thành công.
- [ ] Webhook URL, nếu được sử dụng, được kiểm tra bằng HTTP POST riêng.
- [ ] Token và webhook URL không xuất hiện trong log, exception, file cấu hình commit hoặc artifact CI.
- [ ] Sau khi xoay vòng token, xác minh lại danh tính và kiểm tra luồng gửi trước khi bật traffic production.

## 12. Nguyên tắc cần ghi nhớ

`auth.test` là phép kiểm tra nhanh để biết Slack có chấp nhận token hay không và token đang đại diện cho workspace, user hoặc bot nào. Hãy đối chiếu `team_id` với cấu hình môi trường; khi cần, kiểm tra thêm `bot_id` hoặc `user_id`. Tên workspace hữu ích để đọc log, nhưng ID mới là khóa đối chiếu chính.

Kết quả `auth.test` không chứng minh scope, channel membership hay quyền gửi vào thread. Hãy kiểm tra grant và thử thao tác gửi trong channel thử nghiệm. Với Incoming Webhooks, kiểm tra trực tiếp URL bằng một payload thử vì webhook URL không phải token để gọi `auth.test`. Đưa việc xác minh vào lúc khởi động hoặc sau khi thay credential, không gọi trước mọi message; giữ secret ngoài log và dừng gửi khi identity không khớp để thông báo luôn đi đúng workspace.
