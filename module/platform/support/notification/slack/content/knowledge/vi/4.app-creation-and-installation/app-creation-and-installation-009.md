# Tách app, tài khoản đích và bí mật giữa các môi trường

Một ứng dụng Java/Spring thường chạy ở nhiều môi trường như development, staging và production. Mỗi môi trường có dữ liệu, người dùng, quyền truy cập và mức độ ảnh hưởng khác nhau. Tích hợp Slack cũng cần được tách tương ứng: app Slack nào được cài đặt, app đó hoạt động trong workspace nào, thông báo gửi đến channel nào và ứng dụng đang sử dụng bộ bí mật nào.

Nếu staging dùng nhầm bot token hoặc Incoming Webhook của production, một bài kiểm thử có thể gửi thông báo vào channel vận hành thật. Ngược lại, nếu production dùng nhầm app thử nghiệm, thông báo có thể không đến đúng workspace hoặc thiếu quyền cần thiết. Vì vậy, cần quản lý riêng **ứng dụng Slack**, **đích nhận** và **bí mật xác thực** cho từng môi trường, đồng thời kiểm tra sự khớp nhau của chúng khi ứng dụng khởi động.

## 1. Phân biệt app, workspace, tài khoản và channel

Các khái niệm này liên quan với nhau nhưng không thể dùng thay thế cho nhau:

- **Slack app:** cấu hình tích hợp được tạo trong Slack API. App xác định bot user, OAuth scopes, Event Subscriptions, tính năng tương tác, Incoming Webhooks và các cấu hình liên quan. App có App ID và các loại token hoặc secret riêng.
- **Workspace:** không gian Slack mà người dùng và channel thuộc về. Một app có thể được cài đặt vào một hoặc nhiều workspace nếu chính sách và cấu hình cho phép.
- **Tài khoản người dùng:** danh tính của một thành viên trong workspace. Người dùng có thể cấp quyền cho app hoặc tương tác với bot, nhưng tài khoản người dùng không phải là bot token của ứng dụng.
- **Bot user:** danh tính bot được app sử dụng khi thực hiện hành động trong workspace sau khi app được cài đặt và cấp quyền.
- **Channel hoặc conversation:** đích cụ thể nhận tin nhắn. Channel có ID riêng; tên channel có thể đổi và không nên là định danh duy nhất trong cấu hình định tuyến.
- **Installation:** việc cài đặt app vào một workspace hoặc ngữ cảnh được Slack hỗ trợ. Installation tạo ra thông tin xác thực và phạm vi quyền gắn với đích cài đặt.

Ví dụ, `support-notifier-staging` và `support-notifier-production` có thể là hai Slack app riêng. App staging được cài vào workspace thử nghiệm và đăng vào channel thử nghiệm; app production được cài vào workspace vận hành và đăng vào channel cảnh báo chính thức. Mỗi app có App ID, bot token, Signing Secret và cấu hình webhook riêng.

## 2. Vì sao cần tách theo môi trường?

Tách môi trường giúp kiểm soát rủi ro và làm cho kết quả kiểm thử có thể dự đoán.

### Ngăn thông báo thử nghiệm đi vào nơi làm việc thật

Test tự động có thể tạo hàng loạt sự kiện, gửi nội dung giả lập hoặc cố tình kích hoạt lỗi. Nếu dùng chung webhook production, các tin này có thể làm nhiễu channel vận hành và khiến người trực hiểu nhầm có sự cố. Một workspace hoặc channel thử nghiệm riêng giúp nhóm kiểm tra nội dung, Block Kit, thread và định tuyến mà không ảnh hưởng người nhận thật.

### Giới hạn quyền và phạm vi ảnh hưởng

App production chỉ nên có scope và quyền truy cập cần cho nghiệp vụ production. App development có thể cần quyền thử nghiệm bổ sung, nhưng những quyền đó không nên tự động xuất hiện trong app production. Khi một token bị lộ hoặc cần thu hồi, việc tách app giúp giới hạn phạm vi ảnh hưởng và thay thế credential của môi trường liên quan.

### Giữ cấu hình và dữ liệu độc lập

Workspace, channel, bot user, event subscription URL và quy tắc tương tác có thể khác nhau giữa các môi trường. Tách cấu hình giúp staging kiểm tra được toàn bộ đường đi của thông báo với dữ liệu thử nghiệm trước khi phát hành.

### Dễ kiểm toán và xử lý sự cố

Khi mỗi môi trường có App ID và credential riêng, log có thể ghi nhận tên môi trường, App ID, team/workspace ID và channel ID (không ghi token). Nhóm vận hành có thể xác định nhanh ứng dụng nào đã gửi một thông báo và credential nào cần được thu hồi hoặc xoay vòng.

## 3. Mô hình tách app và workspace

Với ứng dụng có các môi trường phát triển độc lập, mô hình thường dễ kiểm soát nhất là một Slack app cho mỗi môi trường và một workspace thử nghiệm riêng nếu tổ chức có thể cung cấp.

| Thành phần | Development | Staging | Production |
|---|---|---|---|
| Slack app | App dành cho lập trình và thử nghiệm | App mô phỏng cấu hình phát hành | App vận hành chính thức |
| Workspace | Workspace sandbox/dev | Workspace kiểm thử hoặc sandbox | Workspace của tổ chức vận hành |
| Bot user | Bot dev | Bot staging | Bot production |
| Channel đích | `#dev-notifications` | `#staging-notifications` | Channel vận hành được phê duyệt |
| OAuth scopes | Tối thiểu cho test | Khớp nhu cầu staging | Tối thiểu cho production |
| Event/interaction URL | Endpoint dev hoặc tunnel có kiểm soát | Endpoint staging | Endpoint production |
| Bí mật | Secret riêng cho dev | Secret riêng cho staging | Secret production có kiểm soát truy cập chặt |

Tên channel trong bảng chỉ là ví dụ. Khi cấu hình thật, nên lưu channel ID do Slack cung cấp và kiểm tra app đã được mời hoặc có quyền truy cập channel đó. Không dựa vào tên channel để suy ra workspace hoặc quyền truy cập.

### Khi nào có thể dùng chung một app?

Trong một thử nghiệm nhỏ, nhóm có thể dùng một app duy nhất với một workspace sandbox và một channel riêng. Tuy nhiên, dùng chung app cho staging và production làm tăng nguy cơ nhầm endpoint, nhầm token, thay đổi scope ngoài ý muốn hoặc phát hành cấu hình thử nghiệm vào môi trường thật.

Nếu buộc phải dùng chung app, cần có quy tắc kiểm soát rõ: installation và workspace đích được xác định tường minh; secret được phân phối theo môi trường; channel ID được allowlist; deployment production kiểm tra App ID, Team ID và đích nhận trước khi gửi. Đây là phương án có nhiều điều kiện vận hành hơn so với tách app.

## 4. Tách các loại bí mật

Slack có nhiều loại credential phục vụ các mục đích khác nhau. Không gộp chúng vào một biến `SLACK_TOKEN` chung vì rất dễ dùng sai loại hoặc cấp quyền quá rộng.

| Giá trị | Mục đích | Ví dụ định danh | Cách bảo vệ |
|---|---|---|---|
| Bot token | Gọi Slack Web API với quyền của bot trong installation | Thường có tiền tố `xoxb-` | Secret manager; giới hạn quyền đọc theo môi trường |
| App-level token | Mở kết nối Socket Mode khi app dùng cơ chế này | Thường có tiền tố `xapp-` | Secret manager; chỉ cấp scope cần thiết như `connections:write` |
| Signing Secret | Xác minh chữ ký HTTP request gửi đến từ Slack | Không dựa vào tiền tố để nhận diện | Secret manager; chỉ service nhận callback được đọc |
| Incoming Webhook URL | Gửi payload đến channel đã cấu hình | URL HTTPS do Slack cấp | Xem như credential; không ghi log hoặc commit vào Git |
| OAuth client secret | Tham gia quy trình OAuth nếu app triển khai OAuth installation | Secret cấu hình của app | Secret manager; giới hạn quyền truy cập và xoay vòng theo quy trình |

Các giá trị này không thay thế cho nhau. Bot token dùng để gọi API; Signing Secret dùng để xác minh request đến; app-level token dùng để mở kết nối Socket Mode; webhook URL cho phép gửi vào đích đã cấu hình. Chỉ tạo và phân phối loại credential mà môi trường thực sự cần.

### Không đưa bí mật vào mã nguồn hoặc file cấu hình được commit

Không đặt giá trị thật trong `application.yml`, file `.env` được commit, Docker image, manifest công khai, tài liệu hướng dẫn hoặc lệnh shell được lưu vào lịch sử dùng chung. File cấu hình trong repository chỉ nên chứa tên biến môi trường hoặc tham chiếu secret.

Ví dụ dưới đây dùng placeholder và biến môi trường, không chứa credential thật:

```yaml
app:
  environment: ${APP_ENV}

slack:
  app-id: ${SLACK_APP_ID}
  team-id: ${SLACK_TEAM_ID}
  bot-token: ${SLACK_BOT_TOKEN}
  signing-secret: ${SLACK_SIGNING_SECRET:}
  app-token: ${SLACK_APP_TOKEN:}
  webhook-url: ${SLACK_WEBHOOK_URL:}
  destination-channel-id: ${SLACK_CHANNEL_ID}
```

Giá trị rỗng chỉ phù hợp nếu tính năng tương ứng không được bật. Khi production yêu cầu Web API, ứng dụng cần từ chối khởi động hoặc từ chối kích hoạt chức năng gửi nếu `SLACK_BOT_TOKEN` thiếu. Nếu dùng Events API, `SLACK_SIGNING_SECRET` phải có mặt ở service nhận callback. Nếu dùng Socket Mode, `SLACK_APP_TOKEN` phải được cung cấp cho listener. Không nên âm thầm dùng giá trị mặc định của môi trường khác.

## 5. Cấu hình Spring theo môi trường

Spring Profiles giúp chọn cấu hình phù hợp khi chạy local, staging hoặc production. Profile là cơ chế chọn cấu hình, không phải kho lưu bí mật và cũng không tự bảo đảm cách ly credential.

Một cấu trúc có thể dùng:

```text
src/main/resources/
  application.yml
  application-dev.yml
  application-staging.yml
  application-prod.yml
```

File chung khai báo cấu trúc và tên biến môi trường. Các file theo profile có thể chứa giá trị không nhạy cảm như timeout, cờ bật/tắt tính năng hoặc tên secret reference. Credential thật được cấp qua secret manager, biến môi trường của runtime hoặc cơ chế secret của nền tảng triển khai.

Ví dụ file profile chỉ chọn tên môi trường và hành vi:

```yaml
# application-staging.yml
app:
  environment: staging

slack:
  enabled: true
  delivery-mode: web-api
  allow-direct-message: false
```

```yaml
# application-prod.yml
app:
  environment: production

slack:
  enabled: true
  delivery-mode: web-api
  allow-direct-message: false
```

Giá trị `SLACK_BOT_TOKEN`, `SLACK_APP_ID`, `SLACK_TEAM_ID` và `SLACK_CHANNEL_ID` được inject riêng khi triển khai mỗi profile. Không sao chép file chứa secret từ staging sang production.

### Bind cấu hình có kiểu dữ liệu

Trong Spring Boot, có thể gom cấu hình vào một class dùng `@ConfigurationProperties`, sau đó kiểm tra tính hợp lệ khi khởi tạo. Ví dụ sau minh họa cấu trúc; tên package và cách đăng ký bean tùy dự án:

```java
@ConfigurationProperties(prefix = "slack")
@Validated
public record SlackProperties(
        boolean enabled,
        String appId,
        String teamId,
        String botToken,
        String signingSecret,
        String appToken,
        String webhookUrl,
        String destinationChannelId,
        String deliveryMode) {

    @AssertTrue(message = "Slack requires a bot token for Web API delivery")
    public boolean isBotTokenConfiguredForWebApi() {
        return !enabled || !"web-api".equals(deliveryMode)
                || (botToken != null && !botToken.isBlank());
    }
}
```

Trong code thực tế, nên tách validation theo delivery mode và tính năng được bật. Ví dụ, chỉ bắt buộc Signing Secret nếu nhận HTTP Events API; chỉ bắt buộc app-level token nếu dùng Socket Mode; chỉ bắt buộc webhook URL nếu gửi bằng Incoming Webhooks. Không log toàn bộ object properties vì object có thể chứa credential.

## 6. Kiểm tra đích nhận trước khi gửi

Có token hợp lệ chưa đủ để bảo đảm thông báo đi đúng nơi. Cần kiểm tra sự khớp nhau giữa môi trường ứng dụng, Slack app, workspace installation và channel.

Một cấu hình định tuyến nên có tối thiểu:

- Mã môi trường của ứng dụng, ví dụ `development`, `staging` hoặc `production`.
- App ID tương ứng với Slack app được phê duyệt cho môi trường.
- Team ID hoặc workspace ID của installation đích.
- Channel ID được allowlist cho loại thông báo.
- Delivery mode: Web API hay Incoming Webhooks.
- Trạng thái bật/tắt gửi và chính sách fallback nếu gửi thất bại.

Trước khi gửi, có thể kiểm tra các điều kiện sau:

1. Môi trường runtime được xác định rõ và nằm trong danh sách được hỗ trợ.
2. App ID và Team ID cấu hình đúng với installation đã cấp credential.
3. Channel ID thuộc workspace mong đợi và nằm trong allowlist của môi trường.
4. Credential cần thiết đã được nạp từ secret store và không rỗng.
5. Môi trường production không được trỏ tới workspace hoặc channel sandbox, trừ khi đây là cấu hình kiểm thử được phê duyệt.
6. Môi trường development và staging không được sử dụng credential production.

Nếu một kiểm tra quan trọng thất bại, hãy chặn gửi và phát ra lỗi cấu hình rõ ràng. Một thông báo không được gửi thường dễ phát hiện hơn một thông báo thử nghiệm vô tình xuất hiện trong channel production.

### Định tuyến bằng channel ID

Không nên viết logic kiểu `if (environment.equals("prod")) channel = "#alerts"`. Tên channel có thể thay đổi, trùng giữa workspace và không chứng minh bot có quyền gửi vào đó. Hãy cấu hình channel ID riêng theo môi trường, đồng thời kiểm tra installation và quyền truy cập.

Ví dụ cấu hình định tuyến:

```yaml
slack:
  routing:
    deployment: ${SLACK_DEPLOYMENT_CHANNEL_ID}
    operations: ${SLACK_OPERATIONS_CHANNEL_ID}
    support: ${SLACK_SUPPORT_CHANNEL_ID}
```

Các biến trên phải được cấp từ cấu hình riêng của từng môi trường. Với thông báo production, có thể dùng allowlist channel ID được quản trị tập trung và yêu cầu phê duyệt khi thay đổi.

## 7. Quản lý nhiều workspace và OAuth installation

Một ứng dụng Slack có thể được phân phối hoặc cài đặt vào nhiều workspace. Khi đó, không thể giả định một bot token duy nhất đại diện cho mọi installation. Token và thông tin cài đặt có thể khác nhau theo workspace, enterprise hoặc user context mà ứng dụng hỗ trợ.

Nếu ứng dụng chỉ phục vụ một workspace cố định trong từng môi trường, cấu hình một installation rõ ràng có thể đủ. Nếu sản phẩm cho phép nhiều khách hàng tự cài app, cần lưu installation theo khóa định danh phù hợp, chẳng hạn enterprise/team và user khi ngữ cảnh OAuth yêu cầu. Khi nhận event, ứng dụng phải xác định đúng installation tương ứng trước khi gọi Web API.

Một kho installation nên lưu trữ có kiểm soát:

- ID app và định danh workspace/enterprise liên quan.
- Bot user ID và thông tin bot cần cho định tuyến.
- Token đã được mã hóa hoặc bảo vệ bằng cơ chế secret/encryption phù hợp.
- Scope đã cấp và thời điểm cài đặt/cập nhật.
- Trạng thái installation, thu hồi và token rotation nếu áp dụng.

Không ghi token rõ vào bảng log hoặc trả token trong API quản trị. Phân quyền đọc/ghi kho installation theo service account, mã hóa dữ liệu nhạy cảm khi lưu và khi truyền, đồng thời có audit trail cho thao tác cài đặt, thay đổi scope, cập nhật token và gỡ app.

Với OAuth installation, quy trình callback cần xác minh `state` để chống CSRF, kiểm tra workspace/app context và lưu kết quả cho đúng installation. Không chấp nhận callback rồi gắn token vào môi trường chỉ dựa trên tên workspace do client gửi lên.

## 8. Vòng đời bí mật: cấp phát, xoay vòng và thu hồi

Credential không phải cấu hình bất biến. Token có thể bị lộ, người quản trị có thể thay đổi scope, app có thể được cài lại hoặc installation bị thu hồi. Cần có quy trình quản lý vòng đời:

### Cấp phát

1. Tạo Slack app đúng môi trường và workspace mục tiêu.
2. Khai báo OAuth scopes, event subscriptions và tính năng cần thiết theo nguyên tắc quyền tối thiểu.
3. Cài app vào workspace phù hợp và xác nhận bot user có quyền truy cập channel cần dùng.
4. Đưa token, Signing Secret hoặc webhook URL vào secret manager của đúng môi trường.
5. Cấp quyền đọc secret cho service account cần thiết, không chia sẻ rộng cho toàn bộ nhóm hoặc pipeline.
6. Chạy kiểm tra kết nối có kiểm soát tới channel thử nghiệm đã phê duyệt.

### Xoay vòng

Khi Slack hoặc chính sách nội bộ yêu cầu thay credential, hãy cập nhật secret ở môi trường đích, triển khai hoặc reload theo cơ chế được hỗ trợ, xác minh gửi/nhận thành công rồi thu hồi credential cũ khi an toàn. Nếu credential bị lộ, ưu tiên thu hồi ngay theo quy trình sự cố; không chờ đến đợt phát hành kế tiếp.

Không giả định mọi loại token có cùng cách xoay vòng. OAuth token, app-level token, Signing Secret và webhook URL có quy trình quản trị riêng. Hãy thực hiện theo khả năng của Slack và chính sách bảo mật tổ chức.

### Thu hồi và gỡ app

Khi môi trường ngừng hoạt động hoặc app không còn được sử dụng, thu hồi credential và gỡ installation theo quy trình. Xóa secret khỏi secret store, pipeline variable và bản sao cấu hình liên quan. Kiểm tra log triển khai để bảo đảm không còn workload nào đang dùng credential đã thu hồi.

## 9. Phát hành an toàn qua CI/CD

Pipeline nên tách cấu hình theo môi trường và chỉ cho phép job được ủy quyền đọc secret tương ứng. Ví dụ, job staging chỉ nhận secret staging; job production chỉ nhận secret production sau các bước phê duyệt của tổ chức.

Các nguyên tắc thực tế:

- Không đưa secret vào build argument, image layer, artifact, cache hoặc output của pipeline.
- Không in toàn bộ environment variables khi debug.
- Dùng secret reference hoặc workload identity khi nền tảng hỗ trợ, thay vì lưu credential lâu dài trong repository.
- Tách service account và quyền đọc secret theo môi trường.
- Chỉ triển khai manifest/app config production từ nguồn đã được kiểm tra và phê duyệt.
- Kiểm tra App ID, Team ID, channel allowlist và môi trường trước khi bật tính năng gửi.
- Dùng channel kiểm thử cho smoke test; không tạo thông báo giả vào channel vận hành thật.
- Che token, webhook URL và Signing Secret trong exception, trace, metrics label và log.

Một cách kiểm tra an toàn là chạy smoke test với nội dung có tiền tố môi trường, ví dụ `[STAGING] Slack integration check`, tới channel staging đã xác định. Production có thể kiểm tra cấu hình và quyền bằng một bước xác minh được kiểm soát; chỉ gửi thông báo thử nghiệm vào channel production khi quy trình vận hành cho phép rõ ràng.

## 10. Những lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Staging dùng bot token production | Tin thử nghiệm xuất hiện trong workspace thật | Secret riêng theo môi trường và kiểm tra Team ID/App ID |
| Production dùng webhook staging | Thông báo vận hành đi sai channel hoặc workspace | Cấu hình webhook theo môi trường; kiểm tra đích trước khi gửi |
| Dùng tên channel thay cho ID | Định tuyến nhầm khi tên trùng hoặc đổi | Lưu channel ID và workspace ID |
| Dùng một biến `SLACK_TOKEN` cho mọi loại token | Gọi sai API hoặc xác thực sai request | Đặt tên riêng cho bot token, app token và Signing Secret |
| Commit file `.env` hoặc `application-prod.yml` có secret | Credential bị lộ qua Git, artifact hoặc bản sao | Chỉ commit placeholder và secret reference |
| Cấp scope quá rộng cho app production | Tăng phạm vi ảnh hưởng khi credential bị lộ | Least privilege và rà soát scope định kỳ |
| Không kiểm tra installation hoặc bot membership | API gửi thất bại hoặc bot không vào được channel | Xác minh app được cài và bot có quyền truy cập đích |
| Log toàn bộ request/response | Token, webhook hoặc dữ liệu nhạy cảm xuất hiện trong log | Redact trường nhạy cảm và giới hạn nội dung log |
| Dùng chung app nhưng khác cấu hình callback | Event đến nhầm service hoặc môi trường | App riêng hoặc định tuyến callback có kiểm tra installation chặt chẽ |

## 11. Checklist trước khi bật thông báo ở một môi trường

- [ ] Slack app được xác định rõ cho môi trường này.
- [ ] App đã được cài vào đúng workspace và installation còn hiệu lực.
- [ ] App ID, Team ID và bot user ID khớp cấu hình dự kiến.
- [ ] OAuth scopes chỉ bao gồm quyền cần thiết.
- [ ] Bot đã được mời hoặc có quyền truy cập channel đích.
- [ ] Channel ID thuộc allowlist của môi trường.
- [ ] Bot token, Signing Secret, app-level token và webhook URL được lưu riêng theo mục đích và môi trường.
- [ ] Secret không nằm trong Git, image, artifact, log hoặc output CI/CD.
- [ ] Ứng dụng kiểm tra cấu hình bắt buộc khi khởi động.
- [ ] Smoke test gửi tới channel kiểm thử đúng môi trường.
- [ ] Có quy trình xoay vòng và thu hồi credential.
- [ ] Log và metric không làm lộ bí mật.

## 12. Nguyên tắc thiết kế cần giữ

Mỗi môi trường cần một danh tính tích hợp và đích nhận có thể xác minh. Slack app xác định cấu hình và quyền; workspace xác định không gian cài đặt; channel ID xác định nơi nhận; credential xác định quyền mà ứng dụng có thể sử dụng. Các thành phần này phải được cấu hình đồng bộ.

Trong Java/Spring, hãy bind cấu hình theo profile, lấy bí mật từ secret store, kiểm tra App ID/Team ID/channel trước khi gửi và giới hạn quyền của service account. Với ứng dụng đa workspace, lưu installation theo định danh đúng thay vì dùng một token toàn cục. Những kiểm soát này giúp thông báo đến đúng người nhận và giảm nguy cơ một thay đổi hoặc sự cố ở môi trường này ảnh hưởng sang môi trường khác.
