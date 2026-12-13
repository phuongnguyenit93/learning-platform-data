# Chỉ đăng ký loại sự kiện và scopes cần cho tính năng

## 1. Vì sao phải giới hạn event subscriptions và OAuth scopes?

Events API cho phép Slack gửi sự kiện tới ứng dụng khi có hoạt động liên quan xảy ra trong workspace. Một ứng dụng có thể nhận thông báo khi bot được nhắc tên, khi người dùng gửi DM, khi một reaction được thêm hoặc khi file được chia sẻ. Mỗi loại sự kiện mở ra một luồng dữ liệu khác nhau và thường gắn với một quyền OAuth tương ứng.

Nếu đăng ký mọi event có thể có và yêu cầu nhiều scope ngay từ đầu, ứng dụng sẽ nhận dữ liệu không cần thiết, phải xử lý nhiều payload hơn, khó kiểm soát quyền và khó giải thích với workspace admin vì sao app cần quyền rộng. Khi có sự cố, đội phát triển cũng khó xác định event nào thực sự phục vụ tính năng.

Nguyên tắc thiết kế là bắt đầu từ tính năng người dùng cần, xác định đúng event type phát sinh từ tính năng đó, rồi chỉ yêu cầu scope tối thiểu tương ứng. Nếu ứng dụng chỉ cần phản hồi khi bot được mention, thường chỉ cần đăng ký app_mention; không cần đăng ký toàn bộ message events trong public channel, private channel và DM.

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring dùng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để gửi thông báo tới đúng người nhận. Events API là chiều nhận sự kiện từ Slack; Web API và Incoming Webhooks thường là chiều gửi message. Một backend chỉ gửi cảnh báo ra Slack có thể không cần đăng ký event nào. Chỉ bật subscriptions khi tính năng thật sự cần phản ứng với hoạt động trong Slack.

## 2. Ba quyết định phải tách riêng

Khi cấu hình Events API, đừng gộp ba câu hỏi thành một:

1. **Đăng ký event type nào?** Ví dụ app_mention, message.im, reaction_added hoặc file_created.
2. **Cần OAuth scope nào và thuộc loại token nào?** Scope cho Workspace Event và Bot Event có ngữ cảnh cấp quyền khác nhau; cần xem trang tài liệu của event cụ thể.
3. **Nhận event bằng cách nào?** HTTP Request URL hay Socket Mode WebSocket.

Ba quyết định này liên quan nhưng không thay thế nhau. Bật Socket Mode không tự cấp quyền đọc message. Thêm channels:history không tự đăng ký message.channels. Đăng ký app_mention không tự tạo bot user hoặc cài app vào workspace.

Một luồng lựa chọn có thể mô tả như sau:

- Tính năng cần làm gì?
- Hoạt động Slack nào tạo ra dữ liệu cần nhận?
- Event type nào hẹp nhất đáp ứng tính năng?
- Event được nhận theo góc nhìn người dùng hay bot?
- Scope nào được tài liệu event yêu cầu cho góc nhìn đó?
- Dùng HTTP hay Socket Mode để vận chuyển payload?
- Installation nào cần cấp quyền hoặc cài đặt lại?

## 3. Workspace Events và Bot Events

Trong trang Event Subscriptions, Slack chia đăng ký thành hai nhóm chính:

- **Workspace Events:** sự kiện theo góc nhìn của thành viên đã cài đặt/ủy quyền ứng dụng. Các event này yêu cầu OAuth scope tương ứng trong user token grant. Ứng dụng chỉ nhận hoạt động mà người dùng đã ủy quyền có thể nhìn thấy.
- **Bot Events:** sự kiện theo góc nhìn bot user của ứng dụng. Bot chỉ nhận hoạt động trong phạm vi bot có thể truy cập; với channel, membership và quyền của bot vẫn quan trọng. Scope bot cần thiết phụ thuộc event reference và grant của bot.

Không phải event type nào cũng hỗ trợ cả hai loại subscription. Trước khi chọn, mở tài liệu event cụ thể và kiểm tra khả năng tương thích. Nếu event chỉ có trong Workspace Events, không thể chuyển nó thành Bot Event bằng cách thêm bot token. Nếu chọn Bot Events, đừng mặc định bot có thể nhìn thấy mọi private channel hoặc mọi DM trong workspace.

Ví dụ, bot có thể đăng ký app_mention để nhận message trực tiếp nhắc tới bot. Nếu ứng dụng cần đọc mọi message mà một người dùng đã ủy quyền có thể xem, đó là yêu cầu rộng hơn và có thể cần Workspace Events cùng scope đọc lịch sử phù hợp. Chọn perspective đúng giúp quyền được cấp vừa đủ với tính năng.

## 4. Scope chỉ cấp quyền, không tự tạo subscription

OAuth scope cho phép ứng dụng truy cập một loại tài nguyên hoặc gọi một nhóm thao tác. Event subscription nói cho Slack biết ứng dụng muốn nhận loại hoạt động nào. Muốn nhận event, thường phải thỏa cả hai điều kiện:

- Event type đã được đăng ký trong cấu hình app.
- Installation/token có scope phù hợp với event và ngữ cảnh Workspace Event hoặc Bot Event.

Ví dụ, có reactions:read nhưng không đăng ký reaction_added thì ứng dụng không yêu cầu Slack gửi event đó. Ngược lại, đăng ký reaction_added nhưng user token chưa được cấp reactions:read thì Workspace Event tương ứng sẽ không được gửi cho installation đó.

Với Bot Events, Slack đánh giá event theo quyền và khả năng nhìn thấy của bot. Trang event reference có thể liệt kê scope cần thiết; hãy dùng scope được chỉ định cho loại token tương ứng thay vì tự suy ra từ tên event.

## 5. Bảng chọn event type và scope theo tính năng

Bảng sau là các ví dụ thường gặp. Scope phải được kiểm tra lại trên trang event reference hiện hành và trong đúng nhóm bot/user scopes của Slack app.

| Tính năng | Event type nên xem xét | Scope thường liên quan | Lưu ý |
| --- | --- | --- | --- |
| Chỉ phản hồi khi bot được nhắc tên | app_mention | app_mentions:read | Cần bot user; chỉ nhận mention trong conversation mà app là thành viên hoặc được mời tham gia. |
| Nhận message ở public channel | message.channels | channels:history | Chỉ chọn nếu cần xử lý message nói chung; bot chỉ thấy channel bot có thể truy cập. |
| Nhận message ở private channel | message.groups | groups:history | Private channel cần quyền truy cập/membership phù hợp. |
| Nhận DM trực tiếp tới bot | message.im | im:history | app_mention không thay thế event DM. |
| Nhận message trong group DM | message.mpim | mpim:history | Đây là group direct message, khác private channel. |
| Phản ứng khi có emoji reaction mới | reaction_added | reactions:read | Chỉ đăng ký nếu reaction thực sự kích hoạt workflow. |
| Phản ứng khi reaction bị gỡ | reaction_removed | reactions:read | Thường chỉ cần khi ứng dụng phải đồng bộ cả thao tác gỡ. |
| Theo dõi file được tạo/chia sẻ | file_created, file_shared | files:read | Chỉ đăng ký đúng loại thay đổi file mà tính năng sử dụng. |

Scope trong bảng phản ánh yêu cầu thường gặp của event reference; Slack có thể hỗ trợ scope ở ngữ cảnh bot hoặc user tùy event. Không thêm tất cả scope vào cả hai nhóm. Kiểm tra cột Required Scopes và Compatible APIs trên trang event cụ thể trước khi chốt manifest.

## 6. Chọn app_mention thay vì nhận mọi message

Một bot hỗ trợ người dùng trong channel thường chỉ cần phản hồi khi được gọi tên. Trong trường hợp này, app_mention là event chuyên biệt: ứng dụng nhận message có nhắc tới bot thay vì phải nhận toàn bộ message trong channel rồi tự lọc.

Ví dụ luồng:

- Người dùng: @SupportBot kiểm tra trạng thái yêu cầu CS-2048.
- Slack phát event app_mention.
- Ứng dụng đọc nội dung, xác định yêu cầu và phản hồi trong channel hoặc thread.

app_mention cần bot user được cấu hình và cài đặt. Scope liên quan là app_mentions:read. Event này không thay thế message.im: tin nhắn gửi trực tiếp trong DM với bot được chuyển qua message.im, kể cả khi người dùng nhắc tên bot trong DM.

Nếu chỉ cần bot được gọi tên, tránh đăng ký đồng thời message.channels, message.groups, message.im và message.mpim. Việc nhận mọi message tạo ra nhiều payload không liên quan và có thể đòi hỏi thêm quyền đọc lịch sử.

## 7. Chỉ đăng ký đúng loại message event

Slack chia message events theo loại conversation:

- message.channels: message trong public channel.
- message.groups: message trong private channel.
- message.im: message trong direct message channel.
- message.mpim: message trong group direct message.

Không coi message.groups là group DM. Tên groups ở đây đại diện private channel; group DM dùng message.mpim. Trong payload, channel_type giúp nhận biết loại conversation như channel, group, im hoặc mpim.

Hãy chọn event theo phạm vi sản phẩm:

- Nếu bot chỉ xử lý câu hỏi gửi trực tiếp, chọn message.im.
- Nếu bot chỉ trả lời khi được gọi trong public channel, chọn app_mention.
- Nếu bot cần đọc mọi message trong một tập public channel đã tham gia, cân nhắc message.channels.
- Nếu bot cần xử lý message private channel, phải xác minh membership và scope groups:history.
- Nếu tính năng không cần nội dung message, không đăng ký message events chỉ để có thể dùng sau này.

Các message event có thể chứa subtype như message edit, delete, bot message hoặc thread reply. Handler cần lọc subtype và loại message phù hợp với mục tiêu; subscription rộng không có nghĩa mọi payload đều là nội dung người dùng mới cần xử lý.

## 8. Chọn Workspace Event hay Bot Event theo quyền nhìn thấy

Hãy đặt câu hỏi: tính năng cần quan sát hoạt động của người dùng đã ủy quyền hay của bot user?

| Câu hỏi | Workspace Event khi... | Bot Event khi... |
| --- | --- | --- |
| Ai là chủ thể có quyền nhìn thấy? | Thành viên đã cài/ủy quyền ứng dụng. | Bot user của app. |
| Scope được cấp ở đâu? | User token scopes. | Bot token scopes tương ứng. |
| Private channel | Người dùng ủy quyền có quyền truy cập theo grant. | Bot phải có khả năng truy cập channel, thường cần được mời vào. |
| Mục tiêu | Tính năng thay mặt người dùng đã cấp quyền. | Bot phản ứng trong các conversation bot tham gia. |
| Vòng đời quyền | Phụ thuộc user installation/authorization. | Phụ thuộc bot installation và bot scopes. |

Không yêu cầu user token chỉ vì event reference có scope tên giống một bot scope. Xem rõ subscription type và token context. Nếu bot user đáp ứng nhu cầu, ưu tiên mô hình bot để tránh xin quyền cá nhân rộng hơn cần thiết.

## 9. App events và event không cần scope dữ liệu

Một số app lifecycle events theo dõi trạng thái cài đặt hoặc vòng đời app, ví dụ app bị gỡ cài đặt hoặc token bị thu hồi. Slack mô tả app events là loại sự kiện không cần OAuth scope dữ liệu đặc biệt; ứng dụng đăng ký các event lifecycle mà mình cần và nhận chúng trong phạm vi app installation phù hợp.

Không nhầm app events với workspace data events. Muốn đọc message, reaction hoặc file vẫn phải dùng scope và quyền tài nguyên tương ứng. Việc app có thể nhận app_uninstalled không đồng nghĩa app có quyền đọc nội dung channel.

Các event lifecycle hữu ích để cập nhật trạng thái installation:

- Khi app bị gỡ, đánh dấu installation không còn hoạt động và ngừng gửi notification.
- Khi token bị thu hồi, vô hiệu hóa credential tương ứng và yêu cầu cài đặt/ủy quyền lại.
- Khi workspace thay đổi hoặc được migrate, cập nhật mapping workspace/installation theo quy trình hỗ trợ.

Chỉ đăng ký các app events mà hệ thống thực sự xử lý. Một handler nhận event nhưng không có hành động rõ ràng chỉ làm tăng độ phức tạp.

## 10. Tách scope nhận event khỏi scope gửi message

Events API nhận payload từ Slack; việc gửi phản hồi là một thao tác riêng. Ví dụ bot nhận app_mention rồi trả lời bằng chat.postMessage:

- Nhận mention cần scope đọc/nhận event tương ứng, ví dụ app_mentions:read.
- Gửi phản hồi qua Web API cần scope ghi message như chat:write.
- Nếu gửi qua Incoming Webhook, cần webhook grant/URL đã được cấp; webhook không thay thế scope nhận event.
- Nếu upload file, cần scope file phù hợp như files:write.

Không thêm chat:write chỉ vì ứng dụng nhận event, nếu ứng dụng không gửi message. Ngược lại, có chat:write không làm Slack tự gửi app_mention hoặc message event tới backend.

Một ví dụ scope tối thiểu cho bot trả lời khi được mention có thể gồm:

    oauth_config:
      scopes:
        bot:
          - app_mentions:read
          - chat:write
    settings:
      event_subscriptions:
        bot_events:
          - app_mention

Nếu bot chỉ ghi nhận mention mà không trả lời, bỏ chat:write. Nếu app trả lời bằng Incoming Webhook đã cấu hình, đánh giá webhook grant thay vì tự động thêm scope Web API không dùng.

## 11. Ví dụ manifest tối thiểu cho bot chỉ nhận mention

Ví dụ sau bật Socket Mode và đăng ký duy nhất app_mention:

    _metadata:
      major_version: 1
    display_information:
      name: Support Bot
    features:
      bot_user:
        display_name: Support Bot
    oauth_config:
      scopes:
        bot:
          - app_mentions:read
          - chat:write
    settings:
      event_subscriptions:
        bot_events:
          - app_mention
      socket_mode_enabled: true
      org_deploy_enabled: false
      token_rotation_enabled: false

Manifest này là ví dụ cho tính năng bot được nhắc tên và gửi phản hồi. Nếu dùng HTTP Events API, cấu hình request_url thay cho Socket Mode theo hướng dẫn app manifest. Nếu bot không cần gửi message, bỏ chat:write. Không thêm channels:history hoặc groups:history chỉ để nhận mention.

App-level token dùng cho Socket Mode được tạo riêng trong phần App-Level Tokens với scope connections:write; token đó không nằm trong oauth_config.scopes.bot và không cấp quyền đọc message.

## 12. Chọn HTTP Request URL hoặc Socket Mode

Events API có hai cách nhận payload:

| Tiêu chí | HTTP Request URL | Socket Mode |
| --- | --- | --- |
| Kết nối | Slack POST tới endpoint công khai của app. | App mở WebSocket outbound tới Slack. |
| Hạ tầng | Cần HTTPS endpoint có thể truy cập từ Slack. | Không cần public Request URL; phù hợp app chạy sau firewall. |
| Xác minh | Xác minh X-Slack-Signature và timestamp trên raw body. | Kết nối WebSocket đã được xác thực bằng app-level token; xử lý envelope và ACK. |
| Credential kết nối | Signing Secret xác minh inbound request; bot/user token cho Web API. | App-level token xapp với connections:write; bot/user token vẫn dùng cho API theo scope. |
| ACK | Trả HTTP 2xx nhanh, thường trong 3 giây. | Gửi ACK theo envelope_id trong giao thức Socket Mode. |
| Triển khai | Cần public ingress, TLS và bảo vệ endpoint. | Cần quản lý WebSocket connection, reconnect và lifecycle. |

Chọn transport theo hạ tầng và yêu cầu vận hành. Dù chọn cách nào, danh sách event subscriptions và OAuth scopes vẫn cần được chọn tối thiểu theo tính năng. Socket Mode không phải cách để bỏ qua OAuth permission model.

## 13. Socket Mode cần app-level token riêng

Để bật Socket Mode:

1. Bật Socket Mode trong app settings.
2. Tạo app-level token ở phần Basic Information → App-Level Tokens.
3. Cấp scope connections:write cho app-level token.
4. Lưu token dạng secret, thường có tiền tố xapp-, trong secret manager.
5. Dùng Slack SDK/Bolt để mở và quản lý WebSocket connection.
6. Tiếp tục đăng ký đúng event types trong Event Subscriptions.

connections:write cho phép app mở kết nối Socket Mode thông qua apps.connections.open. Nó không cấp quyền đọc channel, reaction hoặc file. Những quyền đó vẫn thuộc bot/user OAuth scopes của event tương ứng.

WebSocket URL được tạo lúc runtime và có thể thay đổi/refresh; không hard-code URL đó vào cấu hình. Dùng SDK để quản lý kết nối, reconnect và các chi tiết giao thức thay vì tự lưu một URL tĩnh.

## 14. ACK event đúng cách và chống xử lý trùng

Slack cần biết ứng dụng đã nhận event. Với HTTP delivery, endpoint phải xác minh request, lưu event vào durable inbox rồi trả HTTP 200 nhanh. Với Socket Mode, payload có envelope_id; client gửi ACK cho envelope đó. ACK chỉ xác nhận đã nhận payload, không có nghĩa workflow nghiệp vụ đã hoàn tất.

Events API có thể retry khi không nhận được ACK hợp lệ. Vì vậy:

- Dùng event_id làm khóa idempotency cho event callback.
- Ghi event vào inbox hoặc queue bền vững trước khi ACK nếu cần bảo đảm không mất công việc.
- Không xử lý nghiệp vụ dài trực tiếp trong request HTTP hoặc reader WebSocket.
- Worker xử lý event sau ACK và cập nhật trạng thái kết quả riêng.
- Bỏ qua event trùng đã được lưu/đã xử lý.

Không đăng ký thêm event để bù cho callback thất bại. Cần sửa ACK, retry và inbox; subscription dư thừa chỉ tạo thêm tải.

## 15. Java Slack SDK/Bolt: đăng ký handler đúng event

Khi dùng Bolt for Java, chỉ đăng ký handler cho event type đã chọn. Ví dụ minh họa bot chỉ xử lý mention:

    AppConfig config = new AppConfig();
    config.setSingleTeamBotToken(botToken);

    App app = new App(config);
    app.event(AppMentionEvent.class, (payload, context) -> {
        AppMentionEvent event = payload.getEvent();
        String channelId = event.getChannel();
        String userId = event.getUser();
        String text = event.getText();

        mentionService.handle(channelId, userId, text);
        return context.ack();
    });

Đây là ví dụ handler Bolt ở mức minh họa; import và API cần khớp phiên bản Slack Bolt/Java SDK đang dùng. Trong production, mentionService nên enqueue công việc và ACK nhanh; tránh gọi hệ thống nghiệp vụ chậm trước khi ACK. Với nhiều workspace, dùng installation-aware token resolver thay vì một singleTeamBotToken cố định.

Nếu ứng dụng chỉ cần app_mention, không tạo handler tổng quát để xử lý mọi message event. Nếu thêm tính năng DM sau này, hãy bổ sung message.im và scope tương ứng trong một thay đổi có chủ đích.

## 16. Xác minh payload và phạm vi dữ liệu

Một event callback thường có envelope gồm team_id, api_app_id, event_id, event_time, type và object event. Payload cũng có thể chứa authorizations hoặc event_context để mô tả ngữ cảnh cài đặt/ủy quyền.

Khi nhận event, ứng dụng nên:

- Kiểm tra api_app_id khớp app đang xử lý.
- Ánh xạ team_id/authorization tới đúng Slack installation và tenant.
- Kiểm tra event type có nằm trong allowlist đã triển khai.
- Chỉ đọc các trường phù hợp với event schema; không giả định mọi event có channel, user hoặc text.
- Áp dụng quyền truy cập dữ liệu trong hệ thống nội bộ trước khi xử lý nội dung.
- Dùng event_id để deduplicate và trace.

Slack chỉ gửi event theo góc nhìn mà app đã được cấp quyền nhìn thấy. Tuy nhiên, ứng dụng vẫn phải kiểm tra tenant và phân quyền của chính mình; việc Slack gửi payload không đồng nghĩa mọi downstream user đều được xem dữ liệu đó.

## 17. Thay đổi subscriptions và scopes sau khi app đã cài

Thêm event type đã có scope phù hợp thường có thể bắt đầu nhận event sau khi cập nhật subscription. Nếu event mới cần scope chưa được installation cấp, cần yêu cầu người dùng/workspace thực hiện OAuth flow hoặc cài đặt lại để grant mới có hiệu lực.

Một số quy tắc cần nhớ:

- Thêm scope trong app configuration không tự cập nhật token đã cấp trước đó.
- Thay đổi OAuth scopes cần re-authorization/reinstall theo luồng phân phối app.
- Với managed apps, thay đổi request_url, bot_events hoặc user_events có thể yêu cầu workspace reinstall trước khi có hiệu lực.
- Xóa event subscription sẽ dừng việc gửi event đó nhưng không tự thu hồi OAuth scopes đã được cấp.
- Muốn giảm quyền đã cấp, cần cập nhật OAuth scope configuration và thực hiện quy trình re-authorization/reinstall phù hợp.

Hãy lập kế hoạch rollout khi thêm event: cập nhật app config, xác định installation nào cần cấp quyền lại, theo dõi tỷ lệ nhận event và có hướng dẫn admin nếu workspace quản lý việc cài đặt.

## 18. Lỗi thường gặp khi đăng ký event và scope

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Subscription đã bật nhưng không nhận event | Chưa chọn đúng event type, scope chưa được grant hoặc app không nhìn thấy conversation. | Kiểm tra subscription, token perspective, scope và membership. |
| Bot nhận mention nhưng không nhận DM | app_mention không phát cho DM conversation. | Đăng ký message.im nếu tính năng cần DM. |
| Không nhận message trong private channel | Chưa đăng ký message.groups, thiếu groups:history hoặc bot/user không có quyền truy cập. | Kiểm tra event, scope và membership. |
| Đã thêm scope nhưng vẫn không nhận event | Installation/token cũ chưa được re-authorize hoặc reinstall. | Hoàn tất OAuth grant mới và kiểm tra token được cập nhật. |
| Socket Mode không mở kết nối | App-level token thiếu connections:write, sai token hoặc Socket Mode chưa bật. | Kiểm tra xapp token và app settings. |
| Có WebSocket nhưng không có event | Event subscriptions chưa được cấu hình hoặc scope/visibility không đủ. | Kiểm tra event type và OAuth grants; Socket Mode không thay thế chúng. |
| Nhận quá nhiều event không liên quan | Đăng ký message.* quá rộng hoặc không lọc event/subtype. | Thu hẹp subscription và lọc theo tính năng. |
| Event bị gửi lại | Endpoint/Socket client ACK chậm hoặc xử lý lỗi. | ACK đúng hạn, lưu inbox và deduplicate bằng event_id. |

## 19. Quy trình chọn subscriptions tối thiểu

Trước khi thêm event hoặc scope, thực hiện lần lượt:

1. Viết rõ tính năng: bot cần phản hồi mention, đọc DM, xử lý reaction hay theo dõi file?
2. Xác định hành động Slack tạo ra event cần nhận.
3. Tìm event type chuyên biệt nhất; ưu tiên app_mention nếu chỉ cần mention thay vì toàn bộ message events.
4. Chọn Workspace Event hay Bot Event theo chủ thể có quyền nhìn thấy dữ liệu.
5. Mở trang event reference và ghi lại required scope, token context và API compatibility.
6. Thêm đúng scope vào bot hoặc user scope list; không sao chép scope sang cả hai nhóm.
7. Chọn HTTP Request URL hoặc Socket Mode dựa trên hạ tầng.
8. Reinstall/re-authorize các installation cần grant mới.
9. Kiểm thử bằng đúng loại conversation và người dùng/bot perspective.
10. Theo dõi event volume và loại bỏ subscriptions không còn phục vụ tính năng.

Một bảng quyết định nội bộ có thể lưu feature → event type → token perspective → required scope → handler → test case. Bảng này giúp mỗi quyền đều có lý do và chủ sở hữu.

## 20. Ví dụ ma trận quyền tối thiểu cho các tính năng của Support Bot

| Tính năng | Event subscription | Bot/user scope | Scope gửi phản hồi |
| --- | --- | --- | --- |
| Bot trả lời khi được mention trong channel | app_mention (Bot Event) | app_mentions:read | chat:write nếu gửi bằng Web API. |
| Bot nhận câu hỏi DM | message.im theo perspective phù hợp | im:history theo token context | chat:write nếu trả lời bằng Web API. |
| Bot xử lý reaction xác nhận | reaction_added | reactions:read theo token context | Không cần scope gửi nếu chỉ ghi nhận; thêm scope ghi chỉ khi phản hồi. |
| Bot đọc file được chia sẻ để xử lý | file_shared hoặc event file phù hợp | files:read theo token context | files:write chỉ khi cần upload/chia sẻ file mới. |
| Backend chỉ gửi cảnh báo định kỳ vào channel | Không cần Events API subscription | Không cần event-reading scope | chat:write hoặc Incoming Webhook grant phù hợp. |

Đây là ma trận khởi đầu, không phải manifest đầy đủ cho mọi workspace. Kiểm tra event reference cụ thể để xác nhận tên event, scope và khả năng bot subscription. Chỉ thêm scope gửi phản hồi khi tính năng thật sự cần gọi API ghi.

## 21. Kiểm thử subscription và quyền

Unit test:

- Danh sách event allowlist chỉ chứa event type đã phê duyệt.
- Payload có event type ngoài allowlist bị bỏ qua hoặc đưa vào dead-letter theo chính sách.
- event_id trùng không kích hoạt xử lý nghiệp vụ lần thứ hai.
- Installation resolver dùng đúng team_id/authorization context.
- Handler mention không xử lý DM nếu message.im chưa được bật.
- Không log token, Signing Secret hoặc nội dung nhạy cảm.

Integration test với Slack app thử nghiệm:

- Cài app với scope tối thiểu và đăng ký một event type.
- Kiểm tra app chỉ nhận event mong muốn trong đúng conversation scope.
- Thu hồi một scope hoặc thử installation cũ để xác minh thiếu grant được phát hiện.
- Bổ sung scope và re-authorize, sau đó xác minh event mới bắt đầu được gửi.
- Với HTTP mode, kiểm tra Request URL, chữ ký và ACK.
- Với Socket Mode, kiểm tra connections:write, WebSocket reconnect và ACK bằng envelope_id.
- Kiểm tra bot không nhận hoạt động từ private channel mà bot không có quyền truy cập.

Không dùng workspace production để thử bằng cách đăng ký mọi message event hoặc cấp quyền đọc rộng. Tạo workspace/channel thử nghiệm và kiểm tra theo từng tính năng.

## 22. Checklist trước khi phát hành

- [ ] Mỗi event subscription gắn với một tính năng cụ thể và có handler sử dụng.
- [ ] Đã chọn event type hẹp nhất đáp ứng yêu cầu.
- [ ] Đã phân biệt Workspace Events với Bot Events.
- [ ] Đã xác minh event có hỗ trợ loại subscription đã chọn.
- [ ] Required OAuth scopes được đặt đúng vào bot hoặc user scope list.
- [ ] Không thêm scope chỉ để dự phòng tính năng chưa có.
- [ ] App chỉ nhận event trong phạm vi người dùng/bot có thể nhìn thấy.
- [ ] Event subscriptions và scope grants được quản lý như hai cấu hình riêng.
- [ ] Socket Mode dùng app-level token connections:write; token này không bị nhầm với bot token.
- [ ] HTTP mode có Request URL HTTPS và xác minh chữ ký.
- [ ] Socket Mode ACK mỗi envelope bằng envelope_id.
- [ ] HTTP/Socket event được ACK nhanh, lưu bền vững và deduplicate bằng event_id.
- [ ] Thay đổi scope đã có kế hoạch re-authorize/reinstall.
- [ ] Có test cho event mong muốn, event ngoài allowlist, quyền thiếu và membership.

## 23. Nguyên tắc cần ghi nhớ

Hãy bắt đầu từ tính năng rồi chọn event type chuyên biệt nhất và scope tối thiểu. Workspace Events hoạt động theo quyền của thành viên đã ủy quyền; Bot Events hoạt động theo góc nhìn và quyền truy cập của bot. Scope cấp quyền nhưng không tự đăng ký event; subscription đăng ký event nhưng không tự cấp quyền. Kiểm tra tài liệu từng event để biết scope, token perspective và khả năng hỗ trợ.

HTTP Request URL và Socket Mode chỉ là hai cách vận chuyển event. Socket Mode cần app-level token connections:write, nhưng vẫn cần event subscriptions và OAuth scopes tương ứng; token app-level không cấp quyền đọc dữ liệu workspace. Trong Java/Spring, duy trì allowlist event type, handler rõ ràng, ACK nhanh, inbox bền vững và deduplicate bằng event_id. Chỉ nhận dữ liệu mà tính năng cần giúp giảm quyền, giảm tải và làm hệ thống thông báo dễ vận hành hơn.

## Tài liệu tham khảo

- [Slack Events API — Permission model and subscriptions](https://docs.slack.dev/apis/events-api/)
- [Slack Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack app_mention event](https://docs.slack.dev/reference/events/app_mention/)
- [Slack message.channels event](https://docs.slack.dev/reference/events/message.channels/)
- [Slack message.groups event](https://docs.slack.dev/reference/events/message.groups/)
- [Slack message.im event](https://docs.slack.dev/reference/events/message.im/)
- [Slack reaction_added event](https://docs.slack.dev/reference/events/reaction_added/)
- [Slack app distribution and subscription changes](https://docs.slack.dev/app-management/distribution/)
