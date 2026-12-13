# Luân chuyển bí mật, thu hồi quyền và xử lý sự cố lộ thông tin

## 1. Quản lý credential trong toàn bộ vòng đời tích hợp

Một tích hợp Slack an toàn cần có quy trình cho toàn bộ vòng đời credential: tạo, cấp quyền, lưu trữ, sử dụng, luân chuyển, thu hồi và xử lý khi bị lộ. Chỉ bảo vệ token lúc triển khai là chưa đủ. Credential có thể xuất hiện trong log, pipeline, bản sao lưu, máy lập trình viên hoặc một endpoint bị xâm nhập sau nhiều tháng vận hành.

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring dùng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để gửi thông báo tới channel hoặc thread. Tùy kiến trúc, ứng dụng có thể giữ bot/user token, app-level token cho Socket Mode, Incoming Webhook URL, Signing Secret, OAuth client secret và refresh token. Mỗi loại có cách thay thế và thu hồi khác nhau; một quy trình chung chỉ nên điều phối các bước, không giả định mọi credential có cùng thao tác.

Mục tiêu vận hành là giảm thời gian từ lúc phát hiện tới lúc cô lập credential, khôi phục gửi thông báo bằng credential mới và xác minh không còn thành phần nào sử dụng giá trị cũ. Đồng thời, cần giữ được dấu vết kiểm toán để biết credential nào thuộc app, workspace, installation và workload nào.

## 2. Phân loại credential trước khi lên kế hoạch rotate

Trước khi thay một secret, xác định nó đang bảo vệ luồng nào và phạm vi ảnh hưởng nếu bị lộ.

| Credential | Công dụng | Khi cần rotate/revoke | Phạm vi cần kiểm tra |
| --- | --- | --- | --- |
| Bot token | Gọi Web API dưới danh nghĩa bot. | Bị lộ, bị thu hồi, nghi có truy cập trái phép hoặc thay đổi installation. | App, workspace, installation và bot scopes. |
| User token | Gọi API dưới danh nghĩa người dùng đã ủy quyền. | Người dùng rời tổ chức, thu hồi consent, token bị lộ hoặc quyền không còn phù hợp. | Người dùng, workspace và user scopes. |
| App-level token | Mở kết nối Socket Mode hoặc dùng API cấp app được hỗ trợ. | Lộ token, thay đổi người quản lý app hoặc nghi kết nối trái phép. | Slack app và các kết nối Socket Mode. |
| Incoming Webhook URL | Đăng message vào channel đã gắn với webhook. | URL xuất hiện trong log/repository hoặc có hoạt động gửi bất thường. | Webhook cụ thể, channel và app installation. |
| Signing Secret | Xác minh chữ ký request HTTP từ Slack. | Secret bị lộ hoặc nghi callback giả mạo. | Tất cả endpoint dùng cùng Slack app Signing Secret. |
| OAuth client secret | Bảo vệ OAuth server-side. | Lộ secret, thay đổi quyền sở hữu app hoặc nghi bị lạm dụng OAuth. | Slack app và các OAuth callback/refresh service. |
| Refresh token | Xin access token mới khi token rotation được bật. | Bị lộ, bị dùng sai, bị thay thế hoặc refresh thất bại bất thường. | Một installation và chuỗi token của installation đó. |

Không dùng tên biến chung như SLACK_SECRET cho nhiều loại. Metadata credential nên ghi loại, app ID, team/workspace ID, installation ID, secret reference, ngày tạo, ngày rotate gần nhất, trạng thái và owner. Không ghi giá trị secret vào metadata.

## 3. Phân biệt rotate, revoke, uninstall và thu hẹp scope

Các hành động này giải quyết những vấn đề khác nhau:

- **Rotate:** thay credential hiện tại bằng credential mới và chuyển workload sang dùng giá trị mới. Dùng khi credential vẫn cần tồn tại nhưng giá trị cũ không còn được tin cậy hoặc cần thay theo lịch.
- **Revoke:** làm credential/token hiện tại mất hiệu lực. Dùng khi secret bị lộ, bị dùng trái phép hoặc không còn cần thiết.
- **Uninstall app:** gỡ installation khỏi workspace hoặc organization theo cơ chế Slack quản lý. Việc này có thể làm các token/khả năng của installation không còn sử dụng được; cần kiểm tra trạng thái thực tế và các workspace liên quan.
- **Thu hẹp scope:** bỏ quyền không còn cần trong cấu hình app, sau đó hoàn tất quy trình re-authorization/reinstall phù hợp để grant mới có hiệu lực.
- **Disable destination:** vô hiệu hóa một channel/webhook mapping ở ứng dụng để sender không thể tiếp tục gửi tới đích đó. Đây là biện pháp containment nội bộ, không thay thế revoke credential ở Slack.

Xóa secret khỏi secret manager hoặc đổi biến môi trường không tự thu hồi token ở Slack. Ngược lại, revoke token ở Slack không tự cập nhật mọi bản sao secret trong database, cache, worker hoặc môi trường triển khai. Cần thực hiện cả hai phía và xác minh.

## 4. Chuẩn bị inventory và owner cho từng credential

Không thể rotate an toàn nếu không biết secret đang được dùng ở đâu. Duy trì inventory gồm:

- Credential ID nội bộ và secret manager reference.
- Credential type và Slack app ID.
- Workspace/team ID, Enterprise ID nếu có, installation ID.
- Service, deployment, job hoặc worker đang đọc credential.
- API scopes đã được cấp và mục đích nghiệp vụ.
- Ngày tạo, hạn sử dụng nếu có, ngày rotate gần nhất.
- Người/nhóm sở hữu và người có quyền phê duyệt.
- Phương án rotate, revoke và kiểm tra sau thay đổi.
- Các bản sao/caches có thể còn giữ phiên bản cũ.

Không dùng giá trị token làm ID hoặc làm nhãn metric. Có thể dùng UUID nội bộ hoặc fingerprint an toàn được tạo bằng HMAC/kỹ thuật phù hợp; không tạo fingerprint từ secret rồi công khai ở nơi không kiểm soát.

Với nhiều workspace, inventory cần phân biệt credential theo installation. Một Slack app có thể được cài ở nhiều workspace; thay token của một installation không nhất thiết xử lý được token của installation khác.

## 5. Xác định sự kiện kích hoạt rotate hoặc revoke

Có thể chia thành hai nhóm chính sách.

**Luân chuyển định kỳ hoặc theo thay đổi:**

- Credential tới hạn theo chính sách tổ chức.
- Nhân sự sở hữu app hoặc workload thay đổi.
- Chuyển môi trường, thay kiến trúc hoặc tách service.
- Bật token rotation hoặc thay đổi OAuth configuration.
- Scope được thu hẹp hoặc cài đặt app được cập nhật.
- Một secret manager key/version cần được thay theo quy định.

**Luân chuyển khẩn cấp hoặc thu hồi:**

- Token/webhook URL/secret xuất hiện trong Git, log, ticket, chat hoặc ảnh chụp màn hình.
- Có request Slack không nhận diện được hoặc hoạt động gửi bất thường.
- Có dấu hiệu credential được dùng từ workload/địa điểm không mong đợi.
- Signing Secret có thể bị lộ hoặc callback giả mạo được phát hiện.
- Nhân viên hoặc nhà cung cấp có quyền truy cập credential rời khỏi phạm vi được phép.
- Secret manager, CI/CD hoặc máy chạy ứng dụng bị xâm nhập.

Không chờ tới lịch rotate định kỳ nếu có dấu hiệu xâm phạm. Xem credential bị lộ là đã mất độ tin cậy cho tới khi được thay thế hoặc thu hồi.

## 6. Quy trình rotate có kiểm soát

Một quy trình rotate tiêu chuẩn nên có các bước:

1. Xác định credential, owner, installation và toàn bộ consumer.
2. Tạo hoặc yêu cầu credential mới bằng cơ chế được Slack hỗ trợ.
3. Lưu giá trị mới vào secret manager dưới version/reference mới.
4. Cấp quyền đọc phiên bản mới cho đúng workload.
5. Triển khai hoặc reload ứng dụng để lấy credential mới.
6. Kiểm tra identity, workspace, scopes và thao tác cần thiết bằng health check an toàn.
7. Chuyển traffic hoặc bật consumer dùng credential mới.
8. Theo dõi lỗi xác thực, lỗi quyền, tỷ lệ gửi và kết nối trong thời gian xác minh.
9. Thu hồi credential cũ khi đã xác nhận chuyển đổi hoàn tất, hoặc thu hồi ngay trong tình huống khẩn cấp.
10. Xác minh mọi bản sao, cache và worker không còn dùng phiên bản cũ; cập nhật inventory và audit record.

Không giả định Slack hỗ trợ giai đoạn overlap cho mọi loại secret. Trước khi lập kế hoạch zero-downtime, kiểm tra cách rotate của loại credential cụ thể và chính sách Slack hiện hành. Nếu credential cũ phải mất hiệu lực ngay khi tạo mới, cần chuẩn bị triển khai đồng bộ và chấp nhận một khoảng gián đoạn được kiểm soát nếu không có cơ chế overlap.

## 7. Luân chuyển bot token và user token

Bot token và user token là access token được cấp trong ngữ cảnh installation/authorization. Cách thay thế phụ thuộc app đang dùng token thông thường hay token rotation.

Với token thông thường, quy trình có thể yêu cầu OAuth re-authorization/reinstallation hoặc revoke token cũ rồi cấp token mới theo flow Slack hỗ trợ. Không tự tạo một chuỗi token giả hoặc sửa token trong database để thay thế. Sau khi có token mới:

- Xác minh token thuộc đúng app và workspace.
- Xác minh loại token và scope đã được grant.
- Cập nhật secret reference của đúng installation.
- Khởi tạo lại Slack SDK client/cache sử dụng credential cũ.
- Kiểm tra một API method an toàn phù hợp với quyền cần dùng.
- Thu hồi token cũ nếu nó vẫn còn hiệu lực và không còn được dùng.

Với user token, cần xem xét người dùng đã ủy quyền và quyền dữ liệu của họ. Không tự chuyển các thao tác user token sang bot token nếu hành vi nghiệp vụ hoặc quyền không tương đương. Nếu người dùng thu hồi consent hoặc rời tổ chức, dừng sử dụng token của họ và cập nhật installation state.

## 8. Quản lý token rotation và refresh token

Khi Slack app bật token rotation, access token có thời hạn và refresh token được dùng để lấy cặp token mới. Ứng dụng phải theo response của Slack, bao gồm thời điểm hết hạn và refresh token mới; không hard-code thời lượng hoặc giả định refresh token cũ dùng lại được vô hạn.

Quy trình refresh an toàn:

1. Xác định access token sắp hết hạn theo expires_in/expiry đã lưu.
2. Claim một refresh lease cho installation để chỉ một worker thực hiện.
3. Lấy refresh token hiện tại từ secret manager hoặc kho mã hóa.
4. Gọi OAuth token endpoint qua TLS với thông tin client và refresh token theo tài liệu Slack.
5. Kiểm tra response, loại token, workspace và thông tin expiry.
6. Lưu access token mới, refresh token mới, expiry và version một cách nguyên tử.
7. Chỉ công bố version mới sau khi lưu hoàn tất.
8. Giải phóng lease và cho các worker dùng credential version mới.
9. Nếu refresh thất bại, phân loại lỗi; không lặp vô hạn với cùng refresh token.

Refresh token rotation có thể tạo race nếu hai worker cùng dùng một refresh token. Dùng distributed lock, lease hoặc compare-and-set theo version. Nếu response bị mất sau khi Slack đã đổi refresh token, trạng thái có thể không rõ; không tiếp tục thử refresh token cũ vô hạn. Chuyển installation sang trạng thái cần đối soát hoặc re-authorization theo tài liệu và chính sách hỗ trợ.

## 9. Thu hồi bot/user access token

Khi một access token cần bị vô hiệu hóa, dùng cơ chế revoke của Slack phù hợp với loại token và quyền caller; API Slack có method auth.revoke cho việc thu hồi access token trong ngữ cảnh được hỗ trợ. Kiểm tra tài liệu method và token type hiện hành trước khi gọi.

Sau khi revoke:

- Xóa hoặc vô hiệu hóa credential reference cũ trong secret manager.
- Đánh dấu installation/token là REVOKED hoặc REAUTH_REQUIRED.
- Dừng các worker đang lấy token cũ.
- Xóa client cache chứa token nếu SDK client giữ credential trong bộ nhớ.
- Kiểm tra API call tiếp theo bị từ chối như dự kiến.
- Nếu app vẫn cần hoạt động, hoàn tất OAuth/reinstall để lấy credential mới.

Không coi việc xóa token trong database là revoke. Cũng không coi việc nhận response revoke thành công là bằng chứng mọi consumer đã ngừng sử dụng bản sao cũ. Cần kiểm tra cache, pod, job chạy nền và secret injection.

## 10. Thu hồi app installation và thu hẹp OAuth scopes

Nếu app không còn được phép hoạt động trong workspace, cần phối hợp uninstall hoặc revoke installation theo cách Slack hỗ trợ. Với Slack Connect, Enterprise Grid hoặc app được quản lý bởi organization admin, quy trình có thể cần owner/admin thực hiện ở cấp phù hợp.

Nếu chỉ cần thu hẹp quyền:

1. Xác định scope nào không còn cần và tính năng nào bị ảnh hưởng.
2. Xóa scope khỏi cấu hình bot/user scope tương ứng.
3. Hoàn tất re-authorization/reinstall để installation nhận grant mới.
4. Kiểm tra token/installation mới chỉ có scope cần thiết.
5. Cập nhật ứng dụng để không còn gọi API phụ thuộc scope đã bỏ.
6. Theo dõi lỗi missing_scope hoặc hành vi phụ thuộc quyền trong giai đoạn chuyển đổi.

Chỉ sửa app manifest hoặc cấu hình scopes không đảm bảo token đã cấp trước đó lập tức mất quyền. Phải hoàn tất luồng cấp quyền lại hoặc thu hồi installation theo yêu cầu Slack. Nếu có sự cố đang diễn ra, thu hồi token/installation khẩn cấp trước, sau đó mới thực hiện bước tinh chỉnh scope.

## 11. Thu hồi hoặc thay Incoming Webhook URL

Incoming Webhook URL là một credential có khả năng đăng message vào channel đã liên kết. Nếu URL bị lộ, hãy coi nó như một token gửi message bị xâm phạm.

Các bước xử lý:

- Xác định webhook URL reference, app, workspace, channel và nơi đã lưu URL.
- Vô hiệu hóa destination mapping ở backend để sender không tiếp tục dùng URL bị nghi lộ.
- Dùng cơ chế quản lý Incoming Webhooks/Slack app hiện hành để thu hồi, xóa hoặc cấp lại webhook theo khả năng Slack cung cấp.
- Cập nhật URL mới vào secret manager; không ghi URL mới vào ticket hoặc log.
- Kiểm tra một message thử trong channel test hoặc quy trình xác minh được phê duyệt.
- Thu hồi URL cũ và xác minh request tới URL cũ không còn được chấp nhận.
- Kiểm tra message bất thường đã được gửi trong thời gian lộ.

Không giả định đổi bot token sẽ làm Incoming Webhook URL cũ mất hiệu lực. Hai credential độc lập. Nếu webhook không thể được thay riêng trong cấu hình hiện tại, phối hợp thay đổi installation/app theo quy trình Slack hỗ trợ và cập nhật các consumer liên quan.

## 12. Rotate Signing Secret mà không làm mất callback

Signing Secret xác minh HTTP request từ Slack tới Events API hoặc Interactivity endpoint. Nếu secret bị lộ, kẻ tấn công có thể tạo chữ ký hợp lệ cho request giả mạo trong phạm vi endpoint chấp nhận, nên cần xử lý nhanh.

Quy trình:

1. Xác định mọi endpoint, service và môi trường dùng Signing Secret của Slack app.
2. Kiểm tra chức năng rotate/regenerate Signing Secret hiện hành trong cấu hình Slack app.
3. Xác định Slack có cho phép giai đoạn chuyển tiếp hoặc overlap giữa secret cũ và mới hay không; không tự giả định.
4. Chuẩn bị cập nhật verifier và secret manager đồng bộ với thao tác regenerate.
5. Nếu Slack hỗ trợ overlap, chỉ chấp nhận các secret đang hợp lệ trong cửa sổ chuyển đổi được tài liệu cho phép; giới hạn thời gian và audit.
6. Nếu không hỗ trợ overlap, phối hợp thời điểm thay secret và triển khai để giảm callback bị từ chối.
7. Gửi callback kiểm thử hợp lệ từ Slack hoặc dùng quy trình kiểm thử đã được phê duyệt.
8. Xác minh chữ ký cũ bị từ chối sau khi hoàn tất chuyển đổi.

Không chấp nhận vô thời hạn cả secret cũ lẫn mới để tránh gián đoạn. Cũng không ghi secret vào cấu hình log/debug để chẩn đoán. Signing Secret không phải bot token; revoke bot token không thay Signing Secret.

## 13. Rotate OAuth client secret và app-level token

OAuth client secret bảo vệ quy trình OAuth server-side. Khi rotate, cập nhật secret ở backend xử lý OAuth code exchange/refresh và kiểm tra flow với installation thử nghiệm. Không gửi client secret tới frontend. Kiểm tra các job, service và môi trường còn dùng phiên bản cũ trước khi thu hồi.

App-level token dùng cho các API cấp app như mở Socket Mode connection. Nếu token bị lộ:

- Thu hồi hoặc tạo lại app-level token theo cơ chế Slack app hiện hành.
- Cập nhật secret reference cho Socket Mode connector.
- Khởi tạo lại WebSocket connection bằng token mới.
- Xác minh reconnect, event delivery và ACK.
- Kiểm tra token cũ không còn mở được kết nối.

App-level token không thay bot/user token để gọi chat.postMessage. Rotate app-level token không tự xử lý bot token, Signing Secret hay webhook URL. Tách riêng các quy trình này để giảm phạm vi thay đổi và dễ xác minh.

## 14. Cô lập ngay khi phát hiện secret bị lộ

Khi có dấu hiệu credential bị lộ, ưu tiên containment trước khi điều tra sâu. Mục tiêu là ngăn credential tiếp tục được dùng trái phép.

Các hành động ban đầu:

1. Mở incident bảo mật và chỉ định incident owner.
2. Xác định loại secret, app, installation, workspace và workload bị ảnh hưởng.
3. Disable destination hoặc job có thể tiếp tục sử dụng credential bị lộ.
4. Chặn đường truy cập bị xâm nhập nếu nghi máy chạy ứng dụng, CI/CD hoặc secret manager bị chiếm quyền.
5. Revoke/rotate credential theo mức độ khẩn cấp.
6. Tạm dừng OAuth installation hoặc integration nếu chưa thể xác định phạm vi an toàn.
7. Giữ lại audit log và bằng chứng cần thiết theo chính sách bảo toàn dữ liệu.

Không trì hoãn revoke chỉ để chờ xác định chính xác ai đã xem secret. Nếu secret công khai trong repository hoặc log có nhiều người truy cập, coi nó đã bị lộ. Trong khi containment diễn ra, tránh gửi thêm thông báo qua chính credential đang bị nghi ngờ.

## 15. Điều tra phạm vi ảnh hưởng và dấu vết sử dụng

Sau khi containment, điều tra để xác định thời gian, phạm vi và hành động có thể đã xảy ra. Ghi nhận:

- Thời điểm secret được tạo, commit, log hoặc chia sẻ.
- Thời điểm phát hiện và thời điểm revoke/rotate.
- Những service, pod, job, người dùng hoặc pipeline có quyền đọc.
- Slack API method, workspace, channel và thời điểm có hoạt động bất thường.
- Message lạ, thay đổi channel, file hoặc hành động khác có thể liên quan.
- OAuth installation, scope changes và token refresh events.
- Callback inbound có chữ ký hợp lệ bất thường hoặc payload không phù hợp.
- Dấu hiệu secret được dùng từ môi trường/địa chỉ không mong đợi nếu có log phù hợp.

Không giả định Slack cung cấp mọi audit event cho mọi workspace/plan. Dùng các nguồn có sẵn như Slack audit logs theo gói/quyền, ứng dụng audit log, CI/CD logs, cloud audit trail, secret manager access logs và deployment history. Ghi rõ khoảng thời gian không có dữ liệu để tránh kết luận quá mức.

## 16. Khôi phục sender và xác minh credential mới

Sau khi credential cũ đã bị vô hiệu hóa, cần phục hồi integration bằng credential mới đã được cấp đúng scope.

Quy trình khôi phục:

1. Tạo/cấp credential mới qua Slack app/OAuth flow hợp lệ.
2. Lưu vào secret manager dưới version mới.
3. Cập nhật installation mapping và secret reference.
4. Khởi động lại hoặc reload các client cần thiết.
5. Xác minh app ID, team ID, installation ID, token type và granted scopes.
6. Gửi một message kiểm thử vào channel test đã được phê duyệt.
7. Kiểm tra webhook, Web API, Events API hoặc Socket Mode tương ứng với loại credential được thay.
8. Bật lại queue/worker theo từng nhóm và theo dõi lỗi.
9. Xác nhận không còn request dùng credential cũ.
10. Đóng incident sau khi owner xác nhận trạng thái ổn định và evidence đã được lưu.

Nếu token mới thiếu scope, không khắc phục bằng cách cấp mọi scope. Xác định method cần dùng, xin scope tối thiểu và hoàn tất re-authorization. Nếu credential mới thuộc sai workspace, dừng gửi và sửa installation resolver trước khi mở lại queue.

## 17. Xử lý bản sao secret trong cache, worker và backup

Một lỗi phổ biến là cập nhật secret manager nhưng ứng dụng vẫn giữ credential cũ trong bộ nhớ. Slack SDK client, connection pool, worker hoặc cache có thể tiếp tục dùng giá trị đã bị revoke.

Hãy xác định:

- Các singleton Slack client có cần được tạo lại không.
- Pod/container nào đang chạy phiên bản cấu hình cũ.
- Worker có giữ token trong object sống lâu hoặc retry queue không.
- Secret có bị copy vào local cache, file tạm hoặc crash dump không.
- Backup database có chứa token plaintext hoặc ciphertext và khóa giải mã ở đâu.
- CI/CD artifact, deployment manifest và pipeline log có giữ secret cũ không.

Sau rotate/revoke, reload hoặc restart có kiểm soát những consumer liên quan, xóa cache credential theo cơ chế an toàn và xác minh phiên bản đang dùng. Không xóa bằng chứng audit cần cho điều tra. Với backup, quản lý quyền truy cập và vòng đời lưu trữ; nếu backup chứa credential bị xâm phạm, đảm bảo giá trị đó đã bị revoke ở Slack nên không còn hữu dụng.

## 18. Thiết kế state và audit trail cho vòng đời credential

Có thể quản lý credential bằng state machine nội bộ:

~~~text
ACTIVE
  -> ROTATION_PENDING
  -> ROTATING
  -> ACTIVE_NEW_VERSION
  -> REVOKED_OLD_VERSION

ACTIVE
  -> COMPROMISED
  -> CONTAINED
  -> REVOKED
  -> REPLACEMENT_PENDING
  -> ACTIVE_NEW_VERSION

ACTIVE
  -> REAUTH_REQUIRED
  -> DISABLED
~~~

Tên trạng thái là quy ước nội bộ. Không nên gộp COMPROMISED với REVOKED: credential có thể đã bị nghi lộ nhưng chưa thu hồi xong. Cũng không đánh dấu ACTIVE_NEW_VERSION trước khi secret mới đã được lưu và consumer xác minh thành công.

Audit record nên chứa:

| Trường | Ý nghĩa |
| --- | --- |
| credential_ref | Tham chiếu nội bộ, không phải secret. |
| credential_type | BOT_TOKEN, WEBHOOK, SIGNING_SECRET... |
| app_id / team_id / installation_id | Phạm vi credential. |
| action | CREATED, ROTATED, REVOKED, DISABLED, REAUTHORIZED. |
| reason | Định kỳ, thay đổi nhân sự, nghi lộ, thu hẹp quyền... |
| actor / approver | Người hoặc workload khởi tạo và phê duyệt. |
| old_version / new_version | Version ID, không chứa giá trị. |
| requested_at / completed_at | Thời gian thực hiện. |
| verification_result | Kết quả xác minh sau thay đổi. |
| incident_id | Liên kết incident nếu có. |

Audit log cần chống sửa đổi trái phép và giới hạn người có quyền đọc. Không ghi secret hoặc giá trị token đã che một phần nếu chính sách không cho phép.

## 19. Ví dụ Java/Spring điều phối rotation an toàn

Một service nội bộ có thể điều phối việc chuyển version credential. Ví dụ sau chỉ minh họa ranh giới trách nhiệm:

~~~java
public RotationResult rotateInstallationCredential(
        InstallationId installationId,
        CredentialType type,
        RotationReason reason) {

    RotationLease lease = rotationLock.acquire(installationId, type);
    try {
        CredentialVersion current =
            credentialStore.loadActiveVersion(installationId, type);

        NewCredential replacement =
            slackCredentialIssuer.issueReplacement(installationId, type);

        credentialStore.storePendingVersion(
            installationId,
            type,
            replacement
        );

        CredentialCheck check =
            slackCredentialVerifier.verify(installationId, replacement);

        if (!check.valid()) {
            credentialStore.markVersionFailed(
                installationId,
                type,
                replacement.versionId()
            );
            return RotationResult.failed(check.reason());
        }

        credentialStore.activateVersion(
            installationId,
            type,
            replacement.versionId()
        );

        consumerRegistry.reload(installationId, type);
        credentialStore.revokeOldVersionWhenSafe(
            installationId,
            type,
            current.versionId()
        );

        audit.recordRotation(
            installationId,
            type,
            reason,
            current.versionId(),
            replacement.versionId()
        );

        return RotationResult.completed();
    } finally {
        lease.release();
    }
}
~~~

Các lớp slackCredentialIssuer, slackCredentialVerifier, credentialStore và consumerRegistry là thành phần nội bộ; không có một API Slack duy nhất thay thế được cho mọi loại credential. Với tình huống compromise, chính sách có thể yêu cầu revoke phiên bản cũ ngay trước khi chờ consumer reload. Không áp dụng trình tự zero-downtime cho sự cố khẩn cấp nếu nó kéo dài thời gian credential bị lạm dụng.

## 20. Diễn tập và kiểm thử quy trình thu hồi

Không chỉ kiểm thử gửi message thành công. Hãy diễn tập những tình huống credential bị thu hồi hoặc bị lộ:

- Bot token bị revoke: sender nhận lỗi xác thực, ngừng retry vô hạn và chuyển installation sang REAUTH_REQUIRED.
- Webhook URL cũ bị vô hiệu hóa: destination mapping bị disable và sender không tiếp tục dùng URL đó.
- Signing Secret đổi: callback hợp lệ vẫn được xử lý theo quy trình chuyển đổi; chữ ký cũ bị từ chối sau khi hết thời gian cho phép.
- OAuth client secret rotate: OAuth code exchange/refresh hoạt động với phiên bản mới.
- Refresh token bị thay thế: chỉ một worker refresh và token version được cập nhật nguyên tử.
- App-level token bị revoke: Socket Mode reconnect thất bại có kiểm soát và cảnh báo vận hành được phát.
- Tenant isolation: credential của installation khác không thể được chọn do caller cung cấp ID.
- Cache stale: mọi instance chuyển sang version mới sau rollout.
- Secret trong log: kiểm tra redaction trên application logs, HTTP client, tracing và CI/CD.
- Backup cũ: xác minh credential đã revoke không còn có thể dùng dù dữ liệu lịch sử vẫn tồn tại.

Dùng Slack app/workspace thử nghiệm và secret giả lập. Không cố tình lộ hoặc revoke credential production để kiểm tra playbook.

## 21. Checklist luân chuyển và thu hồi trước production

- [ ] Có inventory cho từng credential, owner, installation và consumer.
- [ ] Phân biệt rotate, revoke, uninstall và thu hẹp OAuth scopes.
- [ ] Mỗi loại credential có quy trình rotate/revoke phù hợp với Slack.
- [ ] Có secret manager versioning và quyền truy cập theo workload.
- [ ] Có distributed lock/lease cho refresh token và rotation job.
- [ ] Không giả định Slack hỗ trợ overlap cho mọi loại secret.
- [ ] Bot/user token được xác minh theo đúng workspace, token type và scope.
- [ ] Webhook URL có thể bị disable/thu hồi và được thay trong secret store.
- [ ] Signing Secret được đổi có phối hợp với mọi inbound endpoint.
- [ ] OAuth client secret chỉ được sử dụng ở backend.
- [ ] App-level token được quản lý riêng với bot token.
- [ ] Revoke token ở Slack và xóa/vô hiệu hóa mọi bản sao nội bộ.
- [ ] Cache, SDK client, pod, worker và retry queue đã được xử lý.
- [ ] Có playbook containment, investigation, recovery và incident owner.
- [ ] Có audit trail không chứa secret.
- [ ] Có diễn tập định kỳ trên workspace thử nghiệm.

## 22. Nguyên tắc cần ghi nhớ

Luân chuyển bí mật là thay credential đang dùng bằng credential mới; thu hồi làm credential mất hiệu lực; uninstall app và thu hẹp scope là những thao tác ở cấp installation/quyền khác nhau. Không thể thay thế các thao tác này bằng cách xóa token khỏi database hoặc sửa biến môi trường. Luôn xác định loại secret, app, workspace, installation và toàn bộ consumer trước khi hành động.

Khi nghi secret bị lộ, ưu tiên containment và revoke/rotate theo cơ chế Slack hỗ trợ, sau đó điều tra dấu vết, thay credential, cập nhật secret manager, reload client/cache và xác minh sender hoạt động với đúng scope. Token rotation cần xử lý refresh token có tính nguyên tử; Signing Secret, webhook URL, client secret và app-level token có vòng đời riêng. Duy trì inventory, owner, audit trail và diễn tập giúp ứng dụng Java/Spring khôi phục an toàn mà không để credential cũ tiếp tục được sử dụng.
