# Kiểm tra hiển thị và quyền truy cập trong workspace thử nghiệm có đích nhận rõ ràng

Một thông báo Slack gửi thành công về mặt HTTP vẫn có thể thất bại với người nhận: bot đăng vào nhầm channel, bot không có quyền xem hoặc gửi vào channel dự kiến, message hiển thị khác trên mobile, link không mở được, mention không gọi đúng nhóm, hoặc Block Kit làm mất nội dung quan trọng ở client khác.

Vì vậy, kiểm thử tích hợp cần xác nhận cả ba điều: **đúng workspace, đúng đích nhận và đúng trải nghiệm người nhận**. Với hệ thống thông báo Slack cho Java/Spring, hãy dùng một workspace thử nghiệm riêng, cấu hình channel nhận rõ ràng bằng ID, xác minh membership/quyền của bot trước khi gửi, rồi kiểm tra message thực tế trên các Slack client được hỗ trợ.

Bài học này trình bày cách chuẩn bị workspace và destination thử nghiệm, kiểm tra installation và quyền, xác minh route trước khi gọi Slack, kiểm thử Web API và Incoming Webhooks, đánh giá Block Kit trên desktop/mobile, kiểm tra thread, mention, link và accessibility, đồng thời xây dựng smoke test có thể chạy lặp lại mà không làm nhiễu channel thật.

## 1. Mục tiêu và phạm vi của bài kiểm thử

Một bài kiểm thử end-to-end cho Slack notification cần trả lời:

1. Ứng dụng chọn đúng Slack app installation và workspace chưa?
2. Channel hoặc webhook destination có đúng với cấu hình test không?
3. Bot có thể truy cập và gửi message tới đích đó không?
4. Message có xuất hiện đúng nội dung, định dạng và thread không?
5. Người nhận dự kiến có thể nhìn thấy, đọc và mở các liên kết không?
6. Test có tạo bản sao, mention hàng loạt hoặc dữ liệu nhạy cảm không?
7. Khi destination sai hoặc quyền thiếu, ứng dụng có báo lỗi rõ ràng và không gửi sang nơi khác không?

Không chỉ kiểm tra response HTTP 200. Slack Web API thường trả response JSON với trường `ok`; ứng dụng cần xác nhận `ok: true`, channel đúng và có `ts` của message. Với Incoming Webhooks, response thành công thường là HTTP 200 với nội dung `ok`, nhưng cần xác minh message xuất hiện tại channel đã gắn với webhook.

Kiểm thử cần phân biệt:

- **Unit test**: xác minh routing, payload, permission policy và xử lý lỗi mà không gọi Slack.
- **Contract/API test**: xác minh request/response với Slack API hoặc mock server.
- **Smoke test trên workspace thử nghiệm**: gửi message thật vào channel test và xác minh kết quả.
- **Visual/accessibility test**: người kiểm thử mở message trên Slack client và xác nhận cách hiển thị, quyền đọc và thao tác.

Không dùng một message gửi thành công trong mock server để kết luận quyền truy cập hoặc rendering trên Slack đã đúng.

## 2. Tạo workspace thử nghiệm riêng

Nên có một Slack workspace chuyên dùng để kiểm thử tích hợp. Workspace này có thể chứa các channel như:

| Channel thử nghiệm | Mục đích |
|---|---|
| #qa-slack-notifications | Nhận smoke test thông thường |
| #qa-slack-private | Kiểm tra private channel và membership |
| #qa-slack-threads | Kiểm tra root message và thread reply |
| #qa-slack-block-kit | Kiểm tra Block Kit, link và hiển thị |
| #qa-slack-errors | Kiểm tra lỗi có chủ đích và cảnh báo test |

Tên channel chỉ để con người nhận biết. Trong cấu hình và code, dùng channel ID đã xác minh.

Workspace test nên có:

- Slack app test riêng hoặc installation được phân biệt rõ với production.
- Bot user riêng để kiểm tra identity và quyền.
- Tài khoản người kiểm thử với vai trò thành viên channel.
- Một private channel để xác minh quyền truy cập có kiểm soát.
- Dữ liệu giả lập, không chứa thông tin khách hàng hoặc incident thật.
- Quy trình dọn message test và thu hồi credential khi kết thúc thử nghiệm.

Không nên dùng channel production làm nơi thử payload, thử mention hoặc cố tình tạo lỗi quyền. Nếu tổ chức chưa có workspace test, hãy yêu cầu Slack admin cấp môi trường và quyền phù hợp trước khi chạy smoke test thật.

## 3. Đích nhận phải được cấu hình tường minh

Mỗi lần chạy smoke test cần biết chính xác message sẽ đi đâu. Không lấy channel từ tên mặc định ẩn, không dùng channel cuối cùng đã gửi thành công và không fallback sang workspace khác.

Ví dụ cấu hình Spring:

~~~yaml
app:
  slack:
    test:
      enabled: true
      workspace-key: qa-workspace
      channel-id: C012QA12345
      expected-channel-name: qa-slack-notifications
      allow-mentions: false
      allow-fanout: false
~~~

Các giá trị trên là placeholder minh họa. workspace-key phải resolve tới installation test, còn channel-id phải thuộc đúng workspace đó. expected-channel-name chỉ giúp người vận hành đọc cấu hình; channel ID mới là định danh gửi.

Một destination có thể được biểu diễn bằng model:

~~~java
public record SlackTestDestination(
    String workspaceKey,
    String workspaceId,
    String channelId,
    String expectedChannelName,
    boolean allowMentions,
    boolean allowFanout
) {}
~~~

Trước khi gửi, kiểm tra:

- Test mode đang bật.
- Workspace key được allowlist cho test.
- Installation thuộc workspace dự kiến.
- Channel ID thuộc workspace đó.
- Channel chưa bị archive.
- Bot đã được mời vào channel.
- Chính sách test không cho phép fan-out hoặc mention ngoài phạm vi.

Nếu bất kỳ điều kiện nào không đúng, dừng test và trả lỗi cấu hình. Không tự chọn một channel khác để thử cho xong.

### 3.1. Guard chống gửi nhầm production

Có thể thêm guard ở tầng sender:

~~~java
public void assertTestDestination(
        SlackTestDestination destination,
        Set<String> allowedTestWorkspaces,
        String expectedWorkspaceId
) {
    if (!allowedTestWorkspaces.contains(destination.workspaceKey())) {
        throw new IllegalStateException(
            "Workspace is not allowlisted for Slack integration tests"
        );
    }

    if (destination.channelId() == null
            || destination.channelId().isBlank()) {
        throw new IllegalArgumentException(
            "A test channel ID must be configured explicitly"
        );
    }

    if (!expectedWorkspaceId.equals(destination.workspaceId())) {
        throw new IllegalStateException(
            "Destination belongs to an unexpected Slack workspace"
        );
    }
}
~~~

Đoạn guard là ví dụ chính sách. Trong triển khai thực tế, dùng một kiểu cấu hình test riêng, không để test runner ghi đè workspace-key hoặc channel-id bằng giá trị do người gọi tùy ý truyền vào.

Kiểm tra mention và fan-out độc lập với kiểm tra destination:

~~~java
public void assertDeliveryPolicy(
        SlackTestDestination destination,
        int destinationCount,
        boolean messageContainsMention
) {
    if (!destination.allowFanout() && destinationCount > 1) {
        throw new IllegalStateException("Fan-out is disabled for this test");
    }

    if (!destination.allowMentions() && messageContainsMention) {
        throw new IllegalStateException("Mentions are disabled for this test");
    }
}
~~~

Như vậy, một test có thể chủ động bật mention đã được phê duyệt mà vẫn chỉ gửi tới một destination; fan-out và mention là hai quyền riêng biệt.

Một biện pháp bổ sung là yêu cầu test message có prefix dễ nhận biết như [QA SLACK TEST] và reference duy nhất. Prefix giúp người đọc nhận ra dữ liệu thử nghiệm, nhưng không thay thế allowlist workspace/destination.

## 4. Xác minh đúng installation và workspace

Trước khi kiểm tra channel, xác minh credential thuộc Slack app và workspace dự kiến.

Với bot token, có thể gọi auth.test để kiểm tra token hiện tại và nhận thông tin team/user tương ứng. Đối chiếu team ID trả về với workspace ID được cấu hình cho test.

Luồng kiểm tra:

~~~text
Test configuration
       |
       v
Resolve installation by workspace-key
       |
       v
Load bot credential for that installation
       |
       v
Call auth.test
       |
       v
Compare returned team/app identity
       |
       +--> mismatch --> stop test
       |
       v
Inspect configured channel
       |
       v
Check bot membership and send permission
       |
       v
Post test message
~~~

Không log token hoặc Authorization header khi gọi auth.test. Chỉ log credential reference, workspace ID đã được xác minh và kết quả kiểm tra.

Nếu ứng dụng hỗ trợ nhiều workspace, không chỉ kiểm tra token có hợp lệ. Một token hợp lệ của workspace A vẫn có thể gửi nhầm thông báo nếu route đang trỏ tới channel ID của workspace B.

Có thể dùng installation store để resolve:

~~~java
SlackInstallation installation =
    installationRepository.findActiveByWorkspaceKey("qa-workspace")
        .orElseThrow(() ->
            new IllegalStateException("QA Slack installation not found")
        );

if (!installation.workspaceId().equals(expectedWorkspaceId)) {
    throw new IllegalStateException("Unexpected Slack workspace");
}
~~~

SlackInstallation, repository và expectedWorkspaceId là kiểu/giá trị do ứng dụng định nghĩa. Lấy expected workspace ID từ cấu hình test được review, không suy ra từ token của một workspace mặc định.

## 5. Kiểm tra channel tồn tại và đúng loại

Sau khi xác minh workspace, kiểm tra channel ID được cấu hình.

Với Web API, conversations.info có thể cung cấp thông tin channel như ID, tên và trạng thái archive. Quyền đọc cần thiết phụ thuộc loại channel và scopes đã cấp. Không thêm scope rộng chỉ để test; chỉ yêu cầu quyền đọc phù hợp với loại destination mà ứng dụng thực sự hỗ trợ.

Kiểm tra:

- ID trả về khớp channel ID trong test config.
- Channel thuộc workspace đã resolve.
- Channel chưa archive.
- Tên hiển thị phù hợp với expected name nếu có cấu hình.
- Loại channel là public/private theo test case.
- Channel không phải một destination production bị nhập nhầm.

Ví dụ response rút gọn:

~~~json
{
  "ok": true,
  "channel": {
    "id": "C012QA12345",
    "name": "qa-slack-notifications",
    "is_archived": false,
    "is_private": false
  }
}
~~~

Response trên là dữ liệu giả lập để minh họa. Trong test thật, xác minh các field được Slack trả về và xử lý trường hợp ok: false.

Nếu API trả channel_not_found, không nên tự tìm channel cùng tên rồi gửi vào đó. Cùng tên không chứng minh đó là đích nhận đã được phê duyệt. Cập nhật channel ID trong test config sau khi người quản trị xác minh đúng destination.

## 6. Xác minh bot membership và quyền truy cập

Một channel tồn tại không có nghĩa bot có thể gửi message vào đó.

Với channel test, hãy mời bot vào channel theo quy trình quản trị. Đối với private channel, bot cần được mời vào channel; việc biết channel ID không tự cấp quyền truy cập.

Kiểm tra theo từng loại:

| Kiểm tra | Public channel | Private channel |
|---|---|---|
| Channel tồn tại | Có | Có, nếu app có quyền đọc phù hợp |
| Bot membership | Xác minh bot đã ở channel | Bot phải được mời |
| Người kiểm thử đọc được | Xác minh tài khoản test là member | Người kiểm thử phải được mời |
| Sender post được | Kiểm tra bằng quyền bot và test message | Kiểm tra sau khi bot được mời |
| Nội dung riêng tư | Dùng dữ liệu giả lập | Dùng dữ liệu giả lập, giới hạn thành viên |

Có thể dùng conversations.members khi app có scope đọc membership phù hợp để xác minh bot user ID có trong danh sách thành viên. Nếu không có scope đó, có thể dùng kết quả quản trị hoặc một smoke test gửi message có kiểm soát để xác minh khả năng gửi. Không xin scope đọc member rộng hơn nhu cầu chỉ để tiện kiểm thử.

Các lỗi thường gặp:

- not_in_channel: bot chưa tham gia channel.
- channel_not_found: channel ID sai, channel không khả dụng cho installation hoặc bot không thể truy cập.
- missing_scope: token thiếu scope cần thiết.
- is_archived: channel đã archive.
- invalid_auth: token không hợp lệ hoặc không còn được chấp nhận.

Tên lỗi có thể khác theo API method và trạng thái workspace; hãy lưu Slack error code thực tế đã làm sạch để chẩn đoán.

Không xử lý các lỗi quyền bằng cách tự động thêm bot vào mọi channel. Membership là quyết định quản trị; test chỉ nên xác minh và báo thiếu quyền.

## 7. Kiểm tra scope theo chức năng thực tế

Scopes phải phản ánh chức năng của app. Ví dụ:

| Chức năng | Scope hoặc cấu hình liên quan |
|---|---|
| Gửi message bằng Web API | chat:write |
| Gửi message bằng Incoming Webhooks | incoming-webhook trong OAuth flow |
| Đọc thông tin channel | Scope đọc conversation phù hợp với loại channel |
| Đọc danh sách thành viên | Scope đọc membership phù hợp với loại channel |
| Dùng Socket Mode | App-level token có connections:write |

Đây là mapping định hướng, không phải danh sách scope đầy đủ cho mọi API. Hãy kiểm tra tài liệu của method thực tế và loại conversation. Không cấp thêm user scopes hoặc quyền quản trị để làm smoke test đơn giản.

Một test nên xác minh app đang dùng đúng credential type:

- Bot token cho Web API message sender.
- Webhook URL cho Incoming Webhooks sender.
- App-level token cho Socket Mode connection.
- User token chỉ khi test một tính năng thực sự hoạt động theo danh tính user.

Không dùng app-level token để gọi chat.postMessage; cũng không dùng webhook URL như bot token.

## 8. Kiểm thử gửi message bằng Web API

Với Web API, destination được truyền rõ trong tham số channel. Dùng channel ID của workspace test.

Request mẫu:

~~~json
{
  "channel": "C012QA12345",
  "text": "[QA SLACK TEST] Smoke test từ notification-service",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*[QA SLACK TEST]* Notification sender đã kết nối."
      }
    }
  ]
}
~~~

Khi gọi chat.postMessage, xác minh:

1. HTTP response nhận được.
2. JSON có ok: true.
3. channel trong response khớp destination đã cấu hình.
4. Có ts của message.
5. Không có warning hoặc response field bất thường cần xử lý.
6. Message thực tế xuất hiện trong channel dự kiến.

Lưu channel và ts để kiểm tra thread hoặc cleanup theo chính sách test. Không coi HTTP 200 là đủ nếu JSON có ok: false.

Ví dụ kiểm tra kết quả:

~~~java
public void assertSlackPostResult(
        SlackPostMessageResponse response,
        SlackTestDestination destination
) {
    if (response == null || !response.ok()) {
        throw new SlackSmokeTestException("Slack rejected test message");
    }

    if (!destination.channelId().equals(response.channel())) {
        throw new SlackSmokeTestException(
            "Slack response channel differs from configured destination"
        );
    }

    if (response.ts() == null || response.ts().isBlank()) {
        throw new SlackSmokeTestException(
            "Slack did not return a message timestamp"
        );
    }
}
~~~

DTO response và exception là kiểu ứng dụng định nghĩa. Không đưa token, toàn bộ response nhạy cảm hoặc nội dung khách hàng vào exception message.

### 8.1. Kiểm tra thread reply

Sau khi gửi root message, dùng channel và thread_ts của root message để gửi reply. Xác nhận reply nằm dưới đúng root và không tạo một root message thứ hai.

Test nên kiểm tra:

- Root message được gửi tới channel đã cấu hình.
- Reply dùng đúng thread_ts.
- Nội dung reply có reference test.
- Không mention nhóm thật.
- Reply không bị broadcast ra channel chính nếu không nằm trong test case.

Một thread test hoàn chỉnh nên có root message, một reply cập nhật và một reply kết thúc. Sau khi kiểm tra, dọn các message test nếu quy trình workspace cho phép.

## 9. Kiểm thử Incoming Webhooks

Incoming Webhook URL được gắn với destination khi cấu hình/authorize app. Payload webhook không phải cách tùy ý chọn channel như tham số channel của Web API.

Vì vậy, test Incoming Webhooks cần xác minh:

- Webhook URL thuộc installation test.
- Webhook đã được gắn với channel test dự kiến.
- Credential được lấy từ secret store, không từ file test hoặc log.
- Message xuất hiện ở đúng channel đã gắn.
- Không có webhook production trong cấu hình test.

Response thành công thường có HTTP 200 và body ok. Tuy nhiên, cần xác minh trên Slack client để chắc chắn destination thực tế đúng. Không log URL đầy đủ vì URL chính là secret.

Nếu cần đổi channel của webhook, thực hiện quy trình cài đặt/cấu hình webhook tương ứng và lưu URL mới an toàn. Không cố truyền channel trong payload để ghi đè channel đã gắn với webhook.

Nên có test riêng cho Web API và Incoming Webhooks vì cách chọn destination và credential khác nhau.

## 10. Kiểm tra Block Kit trên Slack client

Payload JSON hợp lệ chưa đảm bảo message dễ đọc. Block Kit cần được kiểm tra trên Slack client thực tế, đặc biệt khi message có nhiều section, fields, context, buttons hoặc link.

Một bộ message mẫu có thể gồm:

~~~json
{
  "text": "[QA SLACK TEST] Payment API đang được kiểm tra tại workspace QA. Không có production impact.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "[QA] Kiểm tra notification",
        "emoji": true
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* payment-api\n*Environment:* qa\n*Impact:* Không ảnh hưởng production."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Severity*\nINFO"
        },
        {
          "type": "mrkdwn",
          "text": "*Owner*\nPayments QA"
        }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "<https://example.test/run/123|Mở test run>"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Reference: qa-notification-001"
        }
      ]
    }
  ]
}
~~~

Các trường URL và reference là dữ liệu test giả lập. Không dùng link production có query chứa token hoặc dữ liệu cá nhân.

Kiểm tra các khía cạnh:

- Header không bị cắt hoặc gây hiểu nhầm.
- Severity và environment nhìn thấy ngay.
- Section và fields có thứ tự dễ quét.
- Link có nhãn mô tả.
- Context không chứa thông tin nhạy cảm.
- Message vẫn hiểu được khi block không hiển thị đầy đủ.
- Emoji không phải tín hiệu duy nhất cho severity.
- Nội dung dài không làm mất next action hoặc reference.

### 10.1. Kiểm tra fallback text

Khi message có blocks, trường top-level text nên tóm tắt sự kiện và thông tin thiết yếu để các client hoặc công nghệ hỗ trợ có thể sử dụng.

Không đặt fallback là câu chung chung như New notification. Hãy bao gồm ít nhất:

- Sự kiện hoặc trạng thái.
- Service và environment.
- Impact ngắn.
- Next action hoặc nơi xem chi tiết nếu có.

Đối chiếu fallback text với nội dung hiển thị. Nếu blocks nói incident đã phục hồi nhưng fallback vẫn nói service đang lỗi, test phải thất bại.

### 10.2. Kiểm tra desktop, mobile và theme

Cùng một payload có thể hiển thị khác nhau do chiều rộng màn hình, client version hoặc theme.

Thử tối thiểu:

| Môi trường hiển thị | Điều cần xác minh |
|---|---|
| Slack desktop | Thứ tự block, link, fields và thread |
| Slack mobile | Header, dòng dài, link và nút có dễ thao tác |
| Light theme | Màu sắc và trạng thái có đủ tương phản |
| Dark theme | Nội dung không phụ thuộc màu nền |
| Narrow window | Message vẫn đọc được, thông tin quan trọng không bị ẩn |
| Screen reader | Fallback và thứ tự đọc giữ ngữ cảnh |

Không dùng màu hoặc emoji làm tín hiệu duy nhất. Các nhãn như HIGH, CRITICAL, RESOLVED nên có chữ rõ ràng.

## 11. Kiểm tra link, button và mention

Message test nên có link tới một trang test có thể truy cập bởi tài khoản kiểm thử.

Kiểm tra:

- Link mở đúng hostname và path test.
- Tài khoản kiểm thử có quyền xem.
- Link không redirect sang production ngoài dự kiến.
- URL không chứa access token, webhook URL, client secret hoặc dữ liệu cá nhân.
- Nhãn link mô tả đúng đích.
- Button có action thực sự được xử lý nếu payload dùng interactive component.

Với mention, mặc định tắt trong smoke test. Nếu cần xác minh user group mention, dùng user group riêng trong workspace test và ID đã được xác minh. Không mention @channel, @here hoặc nhóm on-call production.

Một test mention nên kiểm tra cả nội dung render lẫn đối tượng được Slack resolve. Đừng chỉ kiểm tra chuỗi text có chứa cú pháp mention rồi kết luận đúng nhóm đã được gọi.

## 12. Kiểm tra quyền đọc của người nhận

Bot gửi thành công không có nghĩa mọi người trong nhóm mục tiêu đều đọc được message.

Tạo ma trận người kiểm thử:

| Tài khoản test | Channel public | Channel private | Kết quả cần xác nhận |
|---|---|---|---|
| QA member A | Member | Member | Đọc được cả hai |
| QA member B | Member | Không được mời | Đọc public, không đọc private |
| Bot test | Được mời | Được mời | Gửi được tới cả hai |
| User ngoài workspace | Không phải member | Không phải member | Không được coi là audience hợp lệ |

Chỉ dùng tài khoản test do tổ chức quản lý. Không cố kiểm tra quyền bằng cách thêm người thật hoặc tài khoản ngoài tổ chức vào channel production.

Với private channel, xác nhận bot và người nhận đã được mời. Nếu người nhận không có quyền đọc, message có thể được gửi đúng channel nhưng không tới được audience mong muốn.

Nếu ứng dụng có yêu cầu bảo mật theo team, cần kiểm tra cả quyền ở Slack và quyền của hệ thống nguồn. Slack channel membership không tự thay thế authorization của dashboard hoặc incident system.

## 13. Test dữ liệu và quyền riêng tư

Workspace test phải dùng dữ liệu giả lập:

- Service và incident ID có prefix QA.
- Email và user identity giả lập.
- Không có customer payload thật.
- Không có stack trace chứa secret.
- Không có token hoặc URL webhook trong message.
- Link chỉ tới hệ thống test hoặc trang tài liệu công khai phù hợp.

Tạo một test fixture rõ ràng:

~~~json
{
  "notificationId": "qa-notification-001",
  "service": "payment-api",
  "environment": "qa",
  "severity": "INFO",
  "impact": "No production impact",
  "owner": "Payments QA",
  "reference": "QA-INC-001"
}
~~~

Có thể dùng fixture này để kiểm tra formatter và sender. Không lấy một incident production rồi chỉ thay tên channel; payload có thể còn dữ liệu nhạy cảm.

Khi dọn dữ liệu test, giữ lại audit tối thiểu cần thiết như test run ID, thời gian, destination ID và kết quả. Không cần lưu message body đầy đủ nếu không phục vụ điều tra.

## 14. Tự động hóa smoke test trong Java/Spring

Có thể xây dựng một test profile riêng, ví dụ slack-qa, chỉ bật khi có cấu hình destination test.

Ví dụ property:

~~~yaml
spring:
  config:
    activate:
      on-profile: slack-qa

app:
  slack:
    test:
      enabled: true
      workspace-key: qa-workspace
      channel-id: C012QA12345
      allow-mentions: false
      allow-fanout: false
~~~

Test phải dừng ngay nếu enabled là false, workspace không nằm trong allowlist hoặc channel ID chưa được cấu hình.

Ví dụ integration test khung:

~~~java
@SpringBootTest
@ActiveProfiles("slack-qa")
class SlackNotificationSmokeTest {

    @Autowired
    SlackNotificationSender sender;

    @Autowired
    SlackTestDestinationProvider destinationProvider;

    @Test
    void postsToTheConfiguredQaChannel() {
        SlackTestDestination destination =
            destinationProvider.requireExplicitDestination();

        SlackMessage message = SlackMessage.text(
            "[QA SLACK TEST] smoke-test-001"
        );

        SlackDeliveryResult result =
            sender.sendTo(destination, message);

        assertThat(result.ok()).isTrue();
        assertThat(result.channelId())
            .isEqualTo(destination.channelId());
        assertThat(result.messageTs()).isNotBlank();
    }
}
~~~

Các class là ví dụ do ứng dụng định nghĩa. Test thật nên xác minh workspace identity trước khi gọi sender, kiểm tra response ok, channel và timestamp; đồng thời lưu reference để người kiểm thử mở message trên Slack client.

Không chạy smoke test thật trong unit test mặc định hoặc CI cho mọi pull request nếu chưa có credential và workspace test được quản lý. Tách thành job integration có điều kiện, dùng secret từ secret manager và có rate limit riêng.

### 14.1. Tách test không gọi Slack và test gọi Slack thật

| Test | Gọi Slack thật? | Mục tiêu |
|---|---|---|
| Routing unit test | Không | Chọn đúng workspace/channel theo rule |
| Formatter test | Không | Payload và fallback text đúng |
| Permission policy test | Không | Không gửi khi destination chưa được phê duyệt |
| API adapter contract test | Mock server | Serialize request và parse response |
| Slack smoke test | Có | Xác minh token, destination và delivery |
| Visual review | Có | Kiểm tra render trên Slack client |
| Access review | Có | Xác minh người nhận đọc được channel |

Không biến test unit thành test mạng bằng cách để mọi test tự gửi message. Điều đó làm suite chậm, flaky và có thể gây nhiễu channel.

## 15. Xác minh lỗi có kiểm soát

Một bộ test tốt phải chứng minh ứng dụng dừng đúng khi workspace hoặc destination sai.

Các trường hợp:

| Tình huống | Cách tạo trong workspace test | Kết quả mong đợi |
|---|---|---|
| Sai channel ID | Dùng ID giả trong cấu hình test | Dừng trước send hoặc nhận lỗi rõ ràng |
| Bot chưa được mời | Dùng channel test riêng chưa mời bot | Không fallback sang channel khác |
| Private channel không truy cập được | Bot không là member | Báo thiếu quyền |
| Token sai | Dùng credential test đã thu hồi | Báo lỗi auth, không log token |
| Thiếu scope | Dùng app test thiếu scope cần cho API | Báo missing_scope |
| Channel archived | Dùng channel test đã archive | Route blocked |
| Webhook sai | Dùng webhook test đã thu hồi | Báo delivery failure |
| HTTP 429 | Mock Slack API hoặc limiter | Tôn trọng Retry-After |
| HTTP 5xx | Mock response lỗi tạm thời | Retry có giới hạn |
| Slack ok false | Mock JSON error | Không đánh dấu SENT |
| Channel response lệch | Mock channel ID khác destination | Test fail và không coi là thành công |

Không cố ý thu hồi credential hoặc archive channel production để tạo test case. Tạo resource riêng trong workspace test rồi dọn theo quy trình.

## 16. Kiểm tra kết quả và dọn message test

Một smoke test nên tạo message có reference duy nhất, ví dụ qa-run-20261213-001, để người kiểm thử tìm được đúng message.

Sau khi gửi:

1. Xác nhận API response.
2. Mở đúng workspace test.
3. Mở đúng channel đã cấu hình.
4. Tìm message theo reference.
5. Kiểm tra nội dung, blocks, link và thread.
6. Đăng nhập bằng tài khoản người nhận test để xác nhận quyền đọc.
7. Ghi kết quả và message timestamp.
8. Xóa hoặc giữ message theo retention policy của workspace test.

Nếu dùng chat.delete, kiểm tra bot có quyền và message thuộc bot. Không xóa message do người dùng tạo hoặc message ngoài test run. Có thể để lại message nếu workspace test có retention ngắn và channel được dùng riêng cho QA.

Không dọn bằng cách xóa hàng loạt channel hoặc conversation. Dọn đúng message ID/reference đã tạo bởi test run.

## 17. Báo cáo kết quả kiểm thử

Một báo cáo smoke test nên có đủ dữ liệu để tái hiện:

~~~text
Test run: qa-notification-001
Application: notification-service
Slack app: support-notifier-qa
Workspace key: qa-workspace
Workspace ID: T012QA12345
Destination: C012QA12345
Channel: qa-slack-notifications
Transport: Web API
Credential type: bot
Auth check: PASS
Channel check: PASS
Bot membership: PASS
Post response: ok=true
Message timestamp: 1765600000.000100
Thread reply: PASS
Desktop render: PASS
Mobile render: PASS
Reader access: PASS
Mentions: DISABLED
Fan-out: DISABLED
Result: PASS
~~~

Không ghi access token, refresh token, webhook URL hoặc client secret vào báo cáo. Nếu cần đối chiếu credential, dùng credential ID nội bộ hoặc token version.

Có thể lưu báo cáo trong hệ thống CI hoặc test management. Dùng workspace_id, channel_id và test run ID đã được kiểm soát; không dùng tên người thật hoặc dữ liệu khách hàng.

## 18. Checklist trước khi bật Slack notification trên production

- [ ] Workspace test được tách khỏi production.
- [ ] Test installation và credential riêng đã được cấu hình.
- [ ] Test destination có workspace key và channel ID rõ ràng.
- [ ] Sender có guard chặn workspace/channel ngoài allowlist.
- [ ] Bot đã được mời vào channel cần test.
- [ ] Người kiểm thử có quyền đọc channel.
- [ ] Scopes chỉ đủ cho chức năng cần xác minh.
- [ ] Web API và Incoming Webhooks được test riêng.
- [ ] Response ok, channel ID và message timestamp được xác minh.
- [ ] Thread reply trỏ đúng root message.
- [ ] Block Kit được kiểm tra trên desktop và mobile.
- [ ] Fallback text có đủ ngữ cảnh.
- [ ] Link và button mở đúng hệ thống test.
- [ ] Mention và fan-out bị tắt mặc định trong smoke test.
- [ ] Dữ liệu test không chứa secret hoặc thông tin khách hàng.
- [ ] Lỗi token, scope, membership, channel và rate limit được kiểm thử.
- [ ] Test report không chứa credential.
- [ ] Message test được dọn hoặc giữ theo retention policy.
- [ ] Production route chỉ được bật sau khi test workspace và destination đã PASS.

## 19. Nguyên tắc áp dụng

Kiểm thử Slack notification phải xác minh đúng workspace, đúng channel hoặc webhook destination, đúng quyền của bot và đúng trải nghiệm người nhận. Dùng workspace test riêng, cấu hình channel ID tường minh, xác minh installation và membership trước khi gửi. Nếu route sai hoặc bot thiếu quyền, dừng và báo lỗi; không tự fallback sang nơi khác.

Kiểm tra Web API và Incoming Webhooks theo cơ chế riêng, xác minh response và message thực tế. Mở message trên desktop/mobile, kiểm tra Block Kit, fallback text, link, mention, thread và quyền đọc của tài khoản test. Dùng dữ liệu giả lập, hạn chế fan-out, tắt mention mặc định và ghi report không chứa secret.

Chỉ bật production routing sau khi smoke test, visual review và access review đã đạt. Nhờ vậy, một thông báo không chỉ được Slack chấp nhận mà còn tới đúng người, ở đúng nơi và có thể được đọc, hiểu và hành động.

## 20. Tài liệu tham khảo chính thức

- [Slack auth.test](https://docs.slack.dev/reference/methods/auth.test/)
- [Slack conversations.info](https://docs.slack.dev/reference/methods/conversations.info/)
- [Slack conversations.members](https://docs.slack.dev/reference/methods/conversations.members/)
- [Slack chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Slack Block Kit](https://docs.slack.dev/block-kit/)
- [Slack message formatting and accessibility](https://docs.slack.dev/messaging/formatting-message-text/)
- [Slack OAuth scopes](https://docs.slack.dev/reference/scopes/)
- [Java Slack SDK Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
