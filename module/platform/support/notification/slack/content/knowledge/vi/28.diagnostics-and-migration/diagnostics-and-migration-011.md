# Chuyển legacy integration sang Slack app với scopes và danh tính rõ ràng

## 1. Mục tiêu của quá trình chuyển đổi

Một tích hợp Slack cũ thường được xây dựng quanh một webhook URL, một token dùng chung hoặc một custom integration được cấu hình thủ công trong workspace. Cách làm này có thể hoạt động trong thời gian dài, nhưng khi ứng dụng Java/Spring phát triển thành hệ thống gửi thông báo cho nhiều nhóm hoặc nhiều workspace, các giới hạn bắt đầu xuất hiện: khó biết credential thuộc installation nào, khó thu hẹp quyền, khó phân biệt hành động của bot với hành động của người dùng, và khó luân chuyển secret mà không ảnh hưởng các luồng khác.

Chuyển sang Slack app giúp mô hình hóa rõ app identity, bot identity, installation, OAuth scopes và từng transport. Với module SUPPORT_NOTIFICATION_SLACK, mục tiêu là đưa các luồng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit về một kiến trúc có thể kiểm soát: gửi đúng channel hoặc thread, lưu credential theo đúng workspace/installation, giới hạn scope theo tính năng và giữ được khả năng điều tra khi có lỗi.

Không nên coi migration là thao tác thay một chuỗi token trong cấu hình. Đây là thay đổi về danh tính, quyền, định tuyến và vòng đời credential. Cần kiểm kê hệ thống cũ, xác định hành vi cần giữ, tạo Slack app phù hợp, cài đặt/ủy quyền, ánh xạ đích nhận, chuyển traffic theo từng bước và thu hồi tích hợp cũ sau khi xác minh.

## 2. Nhận diện các kiểu legacy integration

Từ legacy có thể chỉ nhiều mô hình khác nhau. Trước khi chọn đích chuyển đổi, hãy xác định hệ thống hiện tại đang dùng loại nào:

| Mô hình cũ | Dấu hiệu | Hướng chuyển đổi thường dùng |
| --- | --- | --- |
| Custom Incoming Webhook | Ứng dụng POST JSON tới URL webhook được tạo thủ công. | Slack app với Incoming Webhooks hoặc Web API. |
| Webhook URL gắn với một channel | URL được lưu trong config cho từng môi trường/channel. | Cấp webhook qua OAuth installation hoặc dùng Web API với destination resolver. |
| Legacy token dùng chung | Một token được nhiều service hoặc workspace sử dụng. | OAuth installation theo workspace và token store có version. |
| Bot/user token cũ | Ứng dụng gọi Web API bằng token được cấp trước đây. | Slack app hiện hành với bot/user scopes rõ ràng và quy trình authorize lại. |
| Outgoing Webhook | Slack gửi HTTP callback khi có message phù hợp. | Events API với event subscriptions; dùng Signing Secret để xác minh. |
| Slash command hoặc interactive callback cũ | Endpoint nhận command, button hoặc dialog payload. | Slack app với Slash Commands/Interactivity và callback verification. |
| RTM hoặc kết nối realtime cũ | Service giữ WebSocket để nhận event. | Events API qua HTTP Request URL hoặc Socket Mode tùy môi trường. |

Một số legacy integration có thể vẫn đang hoạt động trong workspace hiện tại nhưng không còn phù hợp để tạo mới hoặc mở rộng. Khả năng duy trì phụ thuộc loại integration, chính sách Slack và cấu hình workspace. Kiểm tra trạng thái thực tế trong Slack app settings và tài liệu nền tảng trước khi đặt lịch ngừng hoạt động; không giả định tất cả loại cũ đã bị tắt hoặc tất cả đều có thể chuyển đổi tại chỗ.

## 3. Kiểm kê hành vi trước khi thay credential

Lập inventory cho từng integration cũ. Ghi nhận hành vi đang được ứng dụng sử dụng, không chỉ tên token:

- Service Java/Spring, môi trường và owner.
- Slack workspace/team, enterprise context nếu có.
- App hoặc custom integration đang sở hữu credential.
- Credential type: webhook URL, bot token, user token hoặc token khác.
- Channel, private channel, DM hoặc thread đích.
- API method và nội dung scope cần để thực hiện.
- Message format: text, Block Kit, file, attachment hoặc thread reply.
- Inbound callback: Events API, slash command, interaction hay realtime event.
- Retry, rate limit, timeout và cách lưu delivery result.
- Cách xác định người gửi và danh tính hiển thị trong Slack.
- Các consumer khác đang dùng chung credential.
- Tài liệu vận hành, alert và quy trình thu hồi hiện có.

Inventory nên có một hàng cho mỗi luồng nghiệp vụ hoặc credential boundary. Nếu một webhook URL đang được dùng bởi ba service, phải ghi rõ cả ba consumer. Nếu một token được dùng cho nhiều workspace, phải xác minh đó có thực sự là mô hình installation hợp lệ hay là một cấu hình cũ đang bị chia sẻ ngoài dự kiến.

## 4. Xác định mục tiêu migration theo luồng nghiệp vụ

Chia các luồng thành nhóm để chọn transport và quyền mới:

| Nhu cầu | Transport hoặc Slack app capability | Danh tính chính |
| --- | --- | --- |
| Gửi cảnh báo cố định tới một channel | Incoming Webhooks hoặc Web API | Bot/app installation |
| Gửi tới nhiều channel theo recipient key | Web API với chat.postMessage | Bot của installation |
| Gửi reply vào thread | Web API với channel và thread_ts; Incoming Webhook có thể dùng thread_ts khi biết thread phù hợp | Bot/app installation |
| Cập nhật message đã gửi | Web API như chat.update | Bot/user token có scope phù hợp và message ownership cần thiết |
| Nhận event từ workspace | Events API hoặc Socket Mode | Slack app, xác minh request hoặc app-level connection |
| Xử lý button/select/modal | Interactivity Request URL hoặc Socket Mode | Slack app; kiểm tra actor authorization trong ứng dụng |
| Chạy slash command | Slash Commands trong Slack app | Slack app và user gửi command |
| Upload file | Files API hoặc quy trình file được Slack hỗ trợ | Token có scope file cần thiết |

Chọn transport theo yêu cầu. Incoming Webhooks phù hợp khi đích channel gắn cố định với webhook và chỉ cần đăng nội dung. Web API phù hợp khi cần định tuyến động, lấy timestamp để cập nhật message, quản lý thread hoặc dùng các method khác. Không cần chuyển mọi webhook sang Web API nếu một Incoming Webhook do app cấp đã đáp ứng yêu cầu tối thiểu.

## 5. Phân biệt app identity, bot identity và user identity

Migration dễ sai nhất khi hệ thống cũ không ghi rõ ai đang thực hiện hành động.

- **App identity:** định danh Slack app, thường được tham chiếu bằng app ID. App xác định cấu hình, OAuth flow, event subscriptions và Signing Secret.
- **Bot identity:** bot user thuộc app trong một workspace installation. Bot token gọi Web API dưới danh nghĩa bot; bot user ID có thể khác giữa các workspace.
- **User identity:** người dùng Slack đã ủy quyền. User token gọi API dưới danh nghĩa user và chịu phạm vi user scopes.
- **Installation identity:** bản cài app vào workspace hoặc enterprise context. Đây là đơn vị quan trọng để resolve credential, granted scopes và trạng thái cài đặt.
- **Service identity nội bộ:** service/job trong hệ thống Java/Spring khởi tạo notification. Nó không phải Slack user; cần được ghi nhận riêng trong audit.

Không thay user token bằng bot token nếu nghiệp vụ cần hành động thực sự dưới danh nghĩa người dùng. Ngược lại, không dùng user token chỉ để bot message trông giống người gửi là con người. Với thông báo tự động, bot identity thường rõ ràng hơn; nếu cần attribution, đưa tên hệ thống, service hoặc người yêu cầu vào nội dung/audit theo chính sách, không giả mạo danh tính Slack.

## 6. Lập bảng mapping danh tính cũ sang danh tính mới

Tạo mapping được review trước khi bật sender mới:

| Trường cũ | Trường đích | Cách xác định |
| --- | --- | --- |
| Integration/custom webhook ID | app_id + installation_id | Từ Slack app và bản cài mới. |
| Workspace URL/name | team_id hoặc enterprise_id | Lấy từ OAuth installation response và kiểm tra workspace. |
| Bot name cũ | bot_user_id + display name | Bot user của app trong workspace. |
| User token owner | Slack user ID + installation context | Từ OAuth response và identity mapping. |
| Webhook URL | secret_ref + destination metadata | URL mới lưu trong secret manager. |
| Channel name | channel_id | Resolve bằng cấu hình được phê duyệt; không phụ thuộc tên hiển thị. |
| Thread reference | channel_id + thread_ts | Lưu timestamp của message gốc và channel. |
| Service owner | internal_service_id | ID nội bộ của producer/consumer. |

Tên channel có thể thay đổi hoặc trùng giữa workspace. Dùng channel ID trong routing configuration sau khi đã xác minh workspace. Không tự động map theo tên channel rồi gửi production message nếu kết quả có nhiều channel phù hợp.

## 7. Thiết kế Slack app mới

Tạo Slack app thuộc workspace phát triển hoặc tổ chức quản lý phù hợp. Đặt tên thể hiện rõ mục đích, ví dụ Support Notifications, và cấu hình bot display name nhất quán giữa các workspace. Tách app development/test khỏi production khi quy trình vận hành yêu cầu; không dùng một app thử nghiệm với credential production.

Cấu hình app nên thể hiện rõ:

- App owner và nhóm chịu trách nhiệm.
- Redirect URLs cho OAuth.
- Bot user identity và các bot scopes cần thiết.
- User scopes chỉ khi có use case cần user token.
- Incoming Webhooks nếu ứng dụng chọn transport đó.
- Event subscriptions nếu cần nhận Events API.
- Interactivity nếu có button, select hoặc modal.
- Socket Mode nếu không dùng public Request URL hoặc môi trường cần mô hình kết nối đó.
- Token rotation nếu app sử dụng access/refresh token rotation.
- Signing Secret và app-level token được quản lý như secret riêng.

Nếu quản lý app bằng manifest, lưu manifest đã review trong quy trình quản trị cấu hình. Không commit token, Signing Secret, OAuth client secret hoặc webhook URL vào manifest hay repository.

## 8. Thiết kế OAuth scopes theo tính năng

Scopes là quyền API được cấp cho app hoặc user token. Bắt đầu từ use case, sau đó mới chọn scope. Ví dụ:

| Tính năng | Scope/cơ chế có thể cần | Ghi chú |
| --- | --- | --- |
| Gửi message bằng bot | chat:write | Bot cần có quyền truy cập conversation đích. |
| Gửi tới public channel mà bot chưa tham gia | chat:write.public | Chỉ áp dụng cho public channel theo điều kiện Slack; không cấp quyền vào private channel. |
| Dùng Incoming Webhooks | incoming-webhook | OAuth installation trả về webhook configuration tương ứng. |
| Liệt kê public channel | channels:read | Chỉ xin nếu sản phẩm thật sự cần duyệt/tìm channel. |
| Đọc thông tin private channel | groups:read hoặc scope hiện hành tương ứng | Phải có use case và quyền truy cập phù hợp; bot cần membership khi API yêu cầu. |
| Đọc thông tin user | users:read | Không xin chỉ để hiển thị tên nếu Slack user ID là đủ. |
| Nhận event mention | app_mention event subscription và scope tương ứng theo event reference | Event subscription và OAuth scope là hai cấu hình liên quan nhưng khác nhau. |
| Mở Socket Mode | app-level token với connections:write | App-level token không thay bot token khi gọi chat.postMessage. |
| Upload file | Scope file cần thiết theo API/flow đang dùng | Xác minh method và scope hiện hành trước khi cấp. |

Danh sách trên là ví dụ định hướng, không phải manifest đầy đủ cho mọi app. Slack có thể thay đổi scope hoặc yêu cầu scope theo method/event cụ thể; kiểm tra method reference và event reference hiện hành trước khi xin quyền. Không thêm các scope đọc lịch sử, quản lý channel hoặc file chỉ vì có thể sẽ cần trong tương lai.

## 9. Bot scopes và user scopes phải được tách rõ

OAuth configuration phân biệt bot scopes và user scopes. Bot token và user token có danh tính cùng quyền khác nhau; scope không tự biến bot token thành user token hoặc ngược lại.

Một số nguyên tắc:

- Dùng bot scopes cho message tự động do bot gửi.
- Chỉ dùng user scopes khi cần gọi API trong ngữ cảnh người dùng đã cấp quyền.
- Không lưu user token và bot token trong cùng một field không có token_type.
- Không chọn token chỉ bằng tiền tố chuỗi; dùng metadata đã lưu từ OAuth response.
- Không gửi bot token sang luồng API yêu cầu user token.
- Không dùng user token làm credential dùng chung giữa nhiều người.
- Khi user rời tổ chức hoặc thu hồi consent, dừng các thao tác phụ thuộc user token.

Nếu app không cần user token, để danh sách user scopes trống. Điều đó giúp giảm rủi ro và làm danh tính message dễ hiểu hơn cho người nhận.

## 10. Cài đặt app và lưu installation context

Khi workspace cài Slack app qua OAuth, backend nhận thông tin installation và token response. Lưu metadata của installation theo mô hình rõ ràng:

| Field | Mục đích |
| --- | --- |
| installation_id | ID nội bộ duy nhất của bản cài. |
| app_id | Slack app được cài. |
| team_id | Workspace cài app nếu response có. |
| enterprise_id | Enterprise context nếu có. |
| bot_user_id | Slack bot user trong installation. |
| token_type | BOT hoặc USER. |
| granted_scopes | Scope thực tế đã được grant. |
| credential_ref | Secret manager reference hoặc ID bản ghi mã hóa. |
| token_version | Version credential đang active. |
| status | ACTIVE, REAUTH_REQUIRED, REVOKED hoặc DISABLED. |
| installed_at / updated_at | Thời điểm cài và cập nhật. |

Không suy ra installation chỉ từ team name hoặc channel name. Với Enterprise Grid, một app có thể được cài theo enterprise hoặc workspace; lưu context theo response thật và thiết kế resolver xử lý trường hợp team ID không có ở một số event/installation context.

## 11. Bảo vệ OAuth flow trong migration

Migration có thể yêu cầu workspace admin hoặc user cài lại app để cấp scopes mới. OAuth flow cần có:

1. Tạo state ngẫu nhiên, gắn với phiên/giao dịch và thời hạn ngắn.
2. Redirect tới Slack authorize URL với client ID, redirect URI và scopes đã chọn.
3. Xác minh state một lần khi callback quay về.
4. Kiểm tra redirect URI đúng với cấu hình đã đăng ký.
5. Đổi authorization code ở backend bằng OAuth client secret.
6. Xác minh app/workspace/enterprise context từ response.
7. Lưu credential an toàn và ghi installation metadata.
8. Chỉ đánh dấu installation ACTIVE sau khi lưu thành công.

Không chuyển client secret hoặc access token về frontend. Không tự giả định token cũ có thể đổi trực tiếp thành token granular mới. Thực hiện OAuth authorize/reinstall theo flow Slack hỗ trợ, sau đó xác minh scopes thực tế trong response.

## 12. Chọn Incoming Webhooks hay Web API cho từng luồng

Incoming Webhooks do Slack app cấp qua OAuth phù hợp với một destination cố định. URL webhook là secret và gắn với channel được chọn trong quá trình cài/cấu hình. Có thể dùng thread timestamp trong payload khi cần trả lời một thread phù hợp, nhưng webhook không cung cấp toàn bộ khả năng quản lý message như Web API.

Web API phù hợp khi ứng dụng cần:

- Chọn channel động theo destination resolver.
- Gửi message vào thread bằng channel và thread_ts.
- Lưu ts từ response để cập nhật message sau.
- Gọi các method khác ngoài gửi message.
- Phân loại response có cấu trúc và xử lý lỗi theo Slack API.

Không để caller truyền URL webhook tùy ý. Caller chỉ nên truyền recipient key/destination ID đã được phê duyệt; backend resolve installation, channel và credential tương ứng.

## 13. Chuẩn hóa destination mapping

Trước khi chuyển traffic, xây dựng destination registry:

| Field | Ví dụ | Quy tắc |
| --- | --- | --- |
| destination_key | support-critical | ID ổn định do ứng dụng quản lý. |
| installation_id | install-tenant-a | Bản cài app đã xác minh. |
| team_id | T... | Workspace sở hữu destination. |
| channel_id | C... | Slack channel ID đã kiểm tra. |
| transport | WEB_API hoặc INCOMING_WEBHOOK | Chọn theo khả năng cần thiết. |
| credential_ref | secret://... | Reference, không phải secret plaintext. |
| thread_policy | ROOT hoặc REPLY_TO_PARENT | Chính sách gửi thread. |
| status | ACTIVE hoặc DISABLED | Trạng thái routing. |

Mỗi destination phải thuộc đúng installation và tenant. Private channel cần bot membership nếu transport/method yêu cầu. Public channel không có nghĩa mọi token đều được phép gửi; kiểm tra scope và điều kiện Slack tương ứng. Khi channel được đổi tên, ID vẫn là khóa routing ổn định hơn tên hiển thị.

## 14. Di chuyển message format và Block Kit

Legacy integration có thể đang gửi plain text, attachments hoặc format riêng. Chuyển sang Block Kit là cơ hội chuẩn hóa nhưng không nên đổi nội dung nghiệp vụ trong cùng một lần cutover nếu không cần.

Lập mapping:

- Plain text cũ sang text/markdown phù hợp với Slack formatting.
- Attachments cũ sang Block Kit blocks hoặc message text theo use case.
- Link và mention sang Slack link format và user/channel ID chính xác.
- Thread replies sang thread_ts của message gốc.
- Nút hành động cũ sang Block Kit actions có action_id ổn định.
- Nội dung có dữ liệu nhạy cảm phải áp dụng redaction và access policy.

Nếu dùng Block Kit interactivity, cần bật Interactivity trong app, xác minh request signature, ACK nhanh và kiểm tra quyền actor ở backend. Đừng coi việc button chỉ hiển thị cho một nhóm người là cơ chế authorization.

## 15. Chuyển inbound integration sang Events API hoặc Interactivity

Nếu legacy integration nhận message hoặc callback từ Slack, cần migrate inbound flow riêng với outbound sender.

- Outgoing Webhook cũ: xác định điều kiện trigger, chuyển sang Events API subscriptions phù hợp và xử lý event payload theo schema hiện hành.
- Button/menu/dialog cũ: chuyển sang Interactivity endpoint hoặc Socket Mode.
- Slash command: cấu hình Slash Commands trong app và endpoint xử lý command.
- Realtime connection cũ: đánh giá Events API qua HTTP Request URL hoặc Socket Mode.

Với HTTP Request URL, xác minh HMAC-SHA256 bằng Signing Secret trên raw request body và timestamp trước khi parse payload. Với Socket Mode, dùng app-level token có scope phù hợp để mở kết nối và xử lý envelope/ACK theo giao thức Socket Mode. Không áp dụng HTTP signature verification một cách máy móc cho payload Socket Mode.

Event subscription và OAuth scope không phải cùng một thứ. Cần cấu hình đúng event type và cấp scope mà Slack yêu cầu cho event đó. Chỉ subscribe những event ứng dụng thực sự xử lý.

## 16. Cập nhật sender Java/Spring theo adapter

Giữ nghiệp vụ gửi thông báo tách khỏi cách xác thực Slack. Một kiến trúc có thể gồm:

~~~text
NotificationService
    -> DestinationResolver
    -> InstallationResolver
    -> CredentialResolver
    -> SlackTransport
         -> WebApiTransport
         -> IncomingWebhookTransport
    -> DeliveryTracker
~~~

NotificationService nhận loại thông báo và recipient key. DestinationResolver trả channel/thread policy. InstallationResolver xác định app/workspace installation. CredentialResolver lấy đúng credential theo token type/version. Transport gửi bằng Slack SDK hoặc HTTP client. DeliveryTracker lưu accepted, failed, deferred hoặc unknown.

Không để controller hoặc service nghiệp vụ tự đọc một biến global SLACK_TOKEN. Cấu hình nhiều installation cần resolve credential theo tenant/workspace context đã xác thực.

## 17. Không trộn credential cũ và mới trong cùng một biến

Đặt tên cấu hình theo loại và mục đích:

~~~yaml
slack:
  app:
    client-id: SLACK_OAUTH_CLIENT_ID
    client-secret-ref: SLACK_OAUTH_CLIENT_SECRET_REF
    signing-secret-ref: SLACK_SIGNING_SECRET_REF
  installation:
    store: SHARED_INSTALLATION_STORE
  transport:
    default: WEB_API
  token-cache:
    ttl-seconds: 120
~~~

Đây là cấu hình minh họa với placeholder, không chứa secret. Giá trị bot/user token, refresh token và webhook URL nên được lấy qua credential resolver/secret store thay vì nhúng vào file application.yml. Không dùng tên chung SLACK_TOKEN cho bot token, user token và app-level token.

Nếu cần giữ legacy sender trong giai đoạn chuyển tiếp, cấu hình riêng legacy credential reference, owner và ngày decommission. Không cho code path mới tự động fallback sang credential cũ khi credential mới lỗi xác thực; lỗi permission hoặc token revoked cần được xử lý rõ ràng để tránh che giấu migration chưa hoàn tất.

## 18. Kế hoạch cutover theo giai đoạn

Một migration có thể chia thành các giai đoạn:

| Giai đoạn | Công việc | Điều kiện hoàn tất |
| --- | --- | --- |
| 1. Inventory | Liệt kê legacy credential, consumer, destination và hành vi. | Không còn luồng gửi/nhận chưa rõ owner. |
| 2. App setup | Tạo app, bot identity, OAuth config, scopes và endpoints. | Manifest/config được review. |
| 3. Installation | Cài app vào workspace thử nghiệm/production theo kế hoạch. | Installation metadata và credential được lưu an toàn. |
| 4. Mapping | Ánh xạ recipient key, channel ID, thread policy và transport. | Mọi destination có owner và test. |
| 5. Adapter | Thêm transport/credential resolver và delivery tracking. | Unit/integration tests pass. |
| 6. Canary | Gửi vào channel thử nghiệm hoặc nhóm nhận nhỏ. | Không có lỗi identity, permission, routing hoặc duplicate. |
| 7. Cutover | Chuyển traffic theo feature flag hoặc destination group. | Metrics ổn định và owner xác nhận. |
| 8. Decommission | Thu hồi legacy credential và xóa mapping cũ. | Không còn consumer sử dụng integration cũ. |

Không bật song song hai sender cho cùng một notification production nếu chưa có cơ chế chống duplicate. Có thể dùng shadow mode để so sánh quyết định routing mà không gửi message; hoặc gửi canary vào channel test. Khi cần dual-run, mỗi notification phải có idempotency/cutover key để chỉ một transport được quyền tạo side effect.

## 19. Canary, feature flag và rollback

Dùng feature flag theo tenant, workspace hoặc destination key để chuyển dần. Một rollout thực tế có thể bắt đầu với channel test, sau đó một nhóm thông báo ít rủi ro, rồi mới tới cảnh báo critical.

Theo dõi:

- Tỷ lệ accepted/failed theo transport.
- Slack error codes như invalid_auth, missing_scope, not_in_channel hoặc channel_not_found.
- HTTP 429 và Retry-After.
- Destination mismatch hoặc message vào sai channel.
- Duplicate notification và trạng thái UNKNOWN.
- Token refresh/re-authentication.
- Tỷ lệ message có Block Kit render đúng.
- Thời gian queue và latency của sender.

Rollback nên chuyển feature flag về adapter ổn định đã được kiểm chứng và dừng claim job mới trên sender lỗi. Không rollback về credential đã bị lộ hoặc đã bị revoke. Với timeout sau dispatch, không tự gửi lại qua legacy path vì Slack có thể đã nhận message từ sender mới; đưa job vào UNKNOWN/reconciliation trước khi quyết định.

## 20. Xử lý scope mismatch và lỗi cài đặt

Trong cutover, các lỗi thường gặp gồm:

| Lỗi | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| invalid_auth | Token sai, revoked hoặc thuộc installation khác. | Kiểm tra token type, installation mapping và OAuth state; re-authorize khi cần. |
| missing_scope | App chưa được cấp scope cần cho method. | Xác định method/use case, thêm đúng scope tối thiểu rồi hoàn tất re-install/re-authorize. |
| not_in_channel | Bot chưa tham gia conversation hoặc không có quyền truy cập. | Mời bot vào channel theo quy trình được phép; không tự suy ra cần chat:write.public cho private channel. |
| channel_not_found | Channel ID sai, channel đã xóa hoặc token không có quyền thấy channel. | Kiểm tra workspace, installation và destination mapping. |
| invalid_arguments | Payload hoặc field không hợp lệ. | Kiểm tra schema method, Block Kit và thread context. |
| webhook URL invalid/revoked | URL cũ bị thu hồi hoặc cấu hình sai. | Cấp webhook mới qua app installation và cập nhật secret reference. |
| OAuth state mismatch | Callback không khớp giao dịch khởi tạo. | Từ chối callback, kiểm tra session/cookie và bắt đầu OAuth flow mới. |

Không chữa missing_scope bằng cách xin toàn bộ scopes. Không chữa not_in_channel bằng cách thêm quyền đọc channel nếu bot chỉ cần được mời vào channel. Tách lỗi xác thực, lỗi quyền, lỗi destination và lỗi payload để biết đúng nhóm cần xử lý.

## 21. Chuyển đổi token store và refresh lifecycle

Nếu legacy token được lưu trong file cấu hình hoặc biến môi trường, chuyển sang installation store dùng chung:

- Lưu app ID, team/enterprise context, installation ID, bot user ID và granted scopes.
- Lưu credential dưới dạng secret manager reference hoặc ciphertext được mã hóa.
- Gắn token type và token version.
- Lưu expiry và refresh metadata nếu token rotation được bật.
- Giới hạn quyền đọc secret theo workload.
- Dùng distributed lock/lease khi refresh cùng installation.
- Cập nhật token mới nguyên tử và phát cache invalidation.
- Đánh dấu REAUTH_REQUIRED hoặc REVOKED khi credential không còn hợp lệ.

Không copy token cũ sang một key mới rồi coi migration đã hoàn tất. Thực hiện authorize/reinstall theo flow Slack hiện hành và xác minh token mới thuộc đúng app/workspace, có đúng scope và hoạt động với method cần thiết.

## 22. Bảo vệ danh tính và audit sau migration

Sau cutover, message có thể hiển thị dưới bot identity mới thay cho tên integration cũ. Thông báo người dùng và đội vận hành về thay đổi này để họ nhận biết sender hợp lệ.

Audit record nên phân biệt:

- Producer service nội bộ tạo notification.
- Tenant/workspace/installation được chọn.
- Slack bot user hoặc user identity thực hiện API call.
- Destination key, channel reference và thread reference.
- Transport và method.
- Notification ID, attempt ID và kết quả.
- Scope/version metadata cần thiết để điều tra, không phải giá trị secret.

Không ghi token, webhook URL, Signing Secret hoặc OAuth client secret. Không cố giả mạo display name/icon để tạo cảm giác message đến từ user cũ. Nếu cần giữ ngữ cảnh, ghi rõ trong message rằng thông báo được gửi tự động bởi Support Notifications.

## 23. Kiểm thử migration trước khi bật production

Các nhóm test cần có:

- **Identity test:** bot token thuộc đúng app/workspace; user token không bị dùng nhầm cho bot sender; bot_user_id được resolve theo installation.
- **Scope test:** mỗi method chỉ yêu cầu scope cần thiết; missing_scope được phân loại rõ.
- **OAuth test:** state, redirect URI, code exchange, installation mapping và token rotation.
- **Destination test:** recipient key resolve đúng channel ID và workspace; private channel membership được kiểm tra.
- **Transport test:** Incoming Webhook gửi tới channel đã gắn; Web API gửi đúng channel/thread và lưu ts.
- **Inbound test:** Events API signature, Interactivity ACK và Socket Mode envelope được xử lý đúng theo transport.
- **Security test:** webhook URL/token không xuất hiện trong log; caller không thể truyền URL tùy ý hoặc chọn installation khác tenant.
- **Reliability test:** 429, timeout, retry, duplicate, UNKNOWN và re-authorization.
- **Canary test:** message test được gửi đúng nơi, đúng bot identity, format đúng và không tạo duplicate.

Dùng workspace thử nghiệm và credential giả cho unit test. Chỉ dùng Slack workspace test để xác minh các hành vi cần nền tảng thật như OAuth installation, app permissions, bot membership và payload callback.

## 24. Ngừng tích hợp cũ an toàn

Chỉ decommission khi đã xác nhận:

1. Tất cả service/worker đã chuyển sang adapter mới.
2. Không còn deployment hoặc job đọc legacy secret.
3. Destination mapping mới đã được kiểm tra.
4. Dashboard không còn traffic từ legacy sender.
5. Các callback inbound cũ đã được thay bằng Events API/Interactivity hoặc đã tắt.
6. Alert, runbook và owner đã cập nhật.
7. Credential cũ đã được revoke/rotate hoặc webhook đã được thu hồi theo khả năng Slack hỗ trợ.
8. Secret cũ đã được xóa khỏi runtime config, CI/CD và kho secret theo chính sách.
9. Audit record migration và thời điểm decommission được lưu.
10. Nhóm vận hành biết cách xử lý reinstallation hoặc scope change sau này.

Xóa file cấu hình khỏi repository không thu hồi credential ở Slack. Ngược lại, revoke credential cũng không tự xóa mọi bản sao local. Cần xử lý cả hai phía, kiểm tra backup/log theo chính sách và giữ audit evidence cần thiết.

## 25. Checklist production migration

- [ ] Đã inventory mọi legacy integration, credential và consumer.
- [ ] Đã phân biệt outbound webhook, Web API, outgoing event và interactive callback.
- [ ] Đã xác định app identity, bot identity, user identity và installation context.
- [ ] Slack app mới có owner và cấu hình được review.
- [ ] Bot scopes và user scopes được tách rõ, tối thiểu theo use case.
- [ ] OAuth state, redirect URI và server-side code exchange được bảo vệ.
- [ ] Installation metadata lưu đúng app/team/enterprise/bot user context.
- [ ] Token và webhook URL được lưu bằng secret reference hoặc mã hóa.
- [ ] Destination registry dùng recipient key và channel ID đã xác minh.
- [ ] Private channel membership và public channel permission được kiểm tra.
- [ ] Incoming Webhooks và Web API được chọn theo khả năng cần thiết.
- [ ] Inbound Events API/Interactivity có signature verification và ACK phù hợp.
- [ ] Sender Java/Spring dùng adapter và credential resolver theo installation.
- [ ] Có canary, feature flag, metrics và rollback plan.
- [ ] Timeout/UNKNOWN không kích hoạt fallback gây gửi trùng.
- [ ] Legacy credential chỉ bị thu hồi sau khi consumer đã chuyển, trừ trường hợp compromise cần containment ngay.
- [ ] Đã kiểm tra không còn traffic hoặc consumer dùng integration cũ.
- [ ] Runbook, audit và ownership đã cập nhật.

## 26. Nguyên tắc cần ghi nhớ

Migration từ legacy integration sang Slack app là chuyển từ mô hình credential rời rạc sang mô hình app, installation, danh tính và quyền có cấu trúc. Hãy bắt đầu bằng inventory hành vi, xác định transport cho từng luồng và phân biệt app identity, bot identity, user identity cùng installation. Sau đó tạo app, xin scopes tối thiểu, cài đặt qua OAuth, lưu credential an toàn và ánh xạ recipient key tới channel ID đã xác minh.

Trong Java/Spring, dùng DestinationResolver, InstallationResolver, CredentialResolver và transport adapter để tách nghiệp vụ khỏi credential cụ thể. Chuyển traffic theo canary/feature flag, theo dõi scope errors, routing, rate limit và duplicate risk; chỉ decommission legacy credential khi không còn consumer. Không giả định token cũ có thể chuyển trực tiếp, không dùng bot/user token lẫn nhau và không rollback sang credential đã bị thu hồi. Cách tiếp cận theo installation và scope giúp hệ thống Slack notification giữ danh tính rõ ràng, quyền tối thiểu và khả năng vận hành lâu dài.
