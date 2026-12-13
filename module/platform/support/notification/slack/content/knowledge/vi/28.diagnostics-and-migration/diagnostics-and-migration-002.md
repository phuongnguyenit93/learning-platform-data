# Bot gửi được channel công khai nhưng lỗi ở channel riêng tư

Một bot Slack có thể gửi message thành công tới channel công khai nhưng thất bại khi gửi tới channel riêng tư. Tình huống này thường không xuất phát từ lỗi của nội dung message. Nguyên nhân hay gặp là bot chưa được mời vào private channel, token không có quyền phù hợp, ứng dụng đang dùng sai installation/workspace hoặc destination được cấu hình bằng channel ID không truy cập được.

Điểm cần nhớ là quyền gửi tới public channel không tự động cấp quyền vào private channel. Scope chat:write.public cho phép bot gửi tới public channel mà bot chưa tham gia trong các trường hợp Slack hỗ trợ; scope này không cấp quyền truy cập private channel. Với private channel, bot phải được thêm vào channel và token phải thuộc đúng workspace installation. Việc thêm scope đọc metadata cũng không thay thế membership.

    flowchart TD
        A[chat.postMessage loi o private channel] --> B[Verify token va workspace]
        B --> C[Verify channel ID]
        C --> D{Bot la member?}
        D -->|No| E[Channel member adds app/bot]
        D -->|Yes| F{Scopes du?}
        E --> G[Retry diagnostic send]
        F -->|No| H[Request minimum scopes and reauthorize]
        F -->|Yes| I[Check channel state and policy]
        H --> G
        I --> J[Send test message]
        G --> J

## 1. Vì sao public channel hoạt động còn private channel thất bại?

Public channel và private channel có mô hình truy cập khác nhau. Public channel có thể được tìm thấy bởi thành viên workspace theo quyền của họ; private channel chỉ hiển thị cho người dùng và ứng dụng được cấp quyền truy cập. Bot token đại diện cho bot user trong một installation, vì vậy bot phải có quyền truy cập tới channel đích.

Một số tình huống thường gặp:

- Bot đã được mời vào channel công khai nhưng chưa được thêm vào private channel.
- Ứng dụng dùng chat:write.public nên gửi được public channel mà bot chưa tham gia, nhưng scope này không mở private channel.
- Bot token có chat:write nhưng bot chưa phải thành viên của private channel.
- Token thuộc workspace A trong khi private channel thuộc workspace B.
- Ứng dụng lưu channel ID cũ, channel đã bị xóa hoặc channel thuộc một workspace khác.
- Người quản trị đã cài app vào workspace nhưng chưa thêm app vào private channel.
- Chính sách workspace/Enterprise Grid hoặc Slack Connect giới hạn app được phép truy cập.
- Scope đã được thêm trong cấu hình app nhưng installation chưa được authorize lại nên token hiện tại chưa có scope mới.

Không nên kết luận rằng private channel cần một token loại khác. Trong phần lớn luồng gửi bot message, vẫn dùng bot token của đúng installation; cần xác minh membership, channel context và scope.

## 2. Phân biệt scope gửi message và membership

Các scope có vai trò khác nhau:

| Scope hoặc điều kiện | Vai trò | Có tự cấp quyền vào private channel? |
|---|---|---|
| chat:write | Cho bot gọi các method gửi message được hỗ trợ | Không; bot vẫn cần quyền truy cập channel |
| chat:write.public | Cho phép bot gửi tới public channel mà bot chưa tham gia trong phạm vi Slack hỗ trợ | Không |
| groups:read | Đọc metadata private channel mà token có quyền nhìn thấy theo API tương ứng | Không; không tự thêm bot vào channel |
| groups:write | Cho phép một số thao tác quản lý private channel theo method và token phù hợp | Không thay thế quyền/approval cần thiết để truy cập channel |
| Membership của bot | Bot được thêm vào private channel | Đây là điều kiện truy cập quan trọng |

Scope cụ thể còn phụ thuộc Slack API method, loại token và cấu hình app. Luôn kiểm tra danh sách scope yêu cầu của method đang gọi. Không xin groups:read hoặc groups:write chỉ để thử sửa lỗi gửi nếu sender chỉ cần post message và bot có thể được mời vào channel.

Đối với bot gửi message, hãy bắt đầu từ chat:write. Nếu thiết kế cần gửi tới public channel mà bot không tham gia, cân nhắc chat:write.public. Với private channel, yêu cầu một thành viên có quyền thêm app/bot vào channel. Scope đọc channel không thể thay thế thao tác đó.

## 3. Xác nhận đúng bot token và workspace

Trước khi điều tra channel, xác nhận token đang dùng thuộc đúng Slack app và installation. Một hệ thống multi-tenant có thể giữ nhiều bot token; việc chọn nhầm token thường khiến public channel ở workspace này gửi được nhưng private channel ở workspace khác không truy cập được.

Gọi auth.test bằng chính token được sender sử dụng để kiểm tra danh tính bot và workspace context. Đối chiếu:

- App/bot identity có đúng bot đang được cài đặt không?
- Team ID có khớp workspace sở hữu channel không?
- Enterprise ID có đúng context nếu tổ chức dùng Enterprise Grid không?
- Token là bot token của installation hay một user token ngoài dự kiến?
- Installation còn ACTIVE và token chưa bị revoke không?

Ví dụ kiểm tra với Slack Java SDK:

    MethodsClient methods = Slack.getInstance().methods(botToken);

    AuthTestResponse auth = methods.authTest(request -> request);
    if (!auth.isOk()) {
        throw new SlackCredentialException(auth.getError());
    }

    String authenticatedTeamId = auth.getTeamId();
    String authenticatedBotUserId = auth.getUserId();

Tên getter có thể khác theo phiên bản Slack Java SDK. Đoạn code minh họa cách kiểm tra response; không log botToken. Lưu team ID và bot user ID đã xác minh để đối chiếu với installation registry.

Nếu auth.test cho thấy team ID không khớp channel context, dừng gửi và sửa installation resolver. Không thử dùng token của workspace khác hoặc tìm channel theo tên để né lỗi.

## 4. Dùng channel ID thay vì channel name

Trong delivery record, ưu tiên lưu channel ID thay vì tên như #support-private. Channel name có thể thay đổi, có thể trùng ở nhiều workspace và không đủ để xác định destination.

Một destination record nên gắn channel ID với installation:

| Trường | Ví dụ |
|---|---|
| tenant_id | tenant-acme |
| installation_id | inst-acme-prod |
| team_id | T_ACME |
| recipient_key | support-on-call |
| channel_id | C_PRIVATE_SUPPORT |
| transport | WEB_API |
| enabled | true |

Khi gửi, resolve recipient key trong phạm vi installation đã xác thực. Không nhận channel ID từ browser/client rồi dùng trực tiếp nếu chưa kiểm tra tenant và workspace context.

Nếu hệ thống dùng channel name trong cấu hình cũ, thực hiện migration có kiểm soát: tra channel trong đúng workspace, xác nhận channel ID và membership, cập nhật destination record rồi gửi test. Không tự động thay tên channel bằng kết quả đầu tiên của conversations.list.

## 5. Xác minh bot có phải thành viên private channel hay không

Đây là bước chẩn đoán quan trọng nhất. Một bot có thể được cài vào workspace nhưng chưa được thêm vào từng private channel. Cài app vào workspace và thêm bot vào channel là hai thao tác khác nhau.

Với private channel, bot chỉ có thể truy cập khi được cấp membership theo quy trình của workspace. Sau khi bot được mời:

1. Xác nhận người mời đã thêm đúng app/bot vào đúng private channel.
2. Lấy channel ID từ channel details hoặc từ dữ liệu Slack API có quyền truy cập.
3. Gọi conversations.info bằng token của installation để kiểm tra channel metadata khi scope và membership cho phép.
4. Kiểm tra trạng thái membership nếu response cung cấp trường is_member.
5. Nếu cần, kiểm tra danh sách thành viên bằng conversations.members theo scope và quyền tương ứng.
6. Gửi một test message an toàn tới channel.

Không thể dùng conversations.list để khám phá mọi private channel trong workspace nếu bot không có quyền truy cập. Slack cố ý không tiết lộ metadata của private channel cho caller không được phép; một channel không xuất hiện trong danh sách không chứng minh channel không tồn tại.

Ví dụ kiểm tra channel:

    ConversationsInfoResponse info = methods.conversationsInfo(request ->
        request.channel(channelId)
    );

    if (!info.isOk()) {
        throw new SlackDestinationException(info.getError());
    }

    // Kiểm tra channel metadata và membership nếu SDK response cung cấp.

Đây là pseudo-code ở mức SDK; tên response/model accessor tùy phiên bản. Nếu bot chưa phải thành viên, method có thể trả lỗi không tìm thấy hoặc không có quyền thay vì trả metadata. Không suy luận membership từ việc channel name tồn tại trong cấu hình.

## 6. Thêm bot vào private channel

Người quản trị cài Slack app vào workspace không nhất thiết tự động thêm bot vào mọi private channel. Một thành viên của private channel có quyền phù hợp cần thêm app/bot vào channel đó.

Quy trình phổ biến trong Slack:

1. Mở đúng private channel.
2. Mở thông tin/chi tiết channel và khu vực Integrations hoặc Apps.
3. Chọn thêm ứng dụng/bot đã được cài trong workspace.
4. Chọn đúng bot của ứng dụng và xác nhận.
5. Kiểm tra bot xuất hiện trong danh sách thành viên hoặc tích hợp của channel.
6. Chạy test message bằng installation tương ứng.

Tên và vị trí mục giao diện có thể thay đổi theo Slack client và policy của workspace. Nếu người dùng không có quyền thêm app, nhờ channel owner/admin hoặc workspace admin thực hiện. Một số tổ chức yêu cầu admin phê duyệt app trước khi thành viên có thể thêm vào private channel.

Không cố tự động thêm bot vào private channel nếu app chưa có scope và quyền quản trị phù hợp. Không dùng user token của một người khác để vượt qua policy. Khi membership là thao tác quản trị, hãy để người có thẩm quyền thực hiện qua Slack UI hoặc quy trình được workspace cho phép.

## 7. Phân biệt lỗi channel_not_found và not_in_channel

Slack API có thể trả các mã lỗi khác nhau tùy method, token, trạng thái channel và quyền caller. Hai lỗi cần chú ý:

| Mã lỗi | Cách hiểu thường gặp | Hành động |
|---|---|---|
| channel_not_found | Channel ID không tồn tại trong context này hoặc token không được phép nhìn thấy channel | Xác minh team/workspace, channel ID và private-channel membership |
| not_in_channel | Bot không phải thành viên channel cần thao tác | Mời bot vào channel nếu đó là private channel; kiểm tra membership |

Với private channel, Slack có thể trả channel_not_found để không tiết lộ sự tồn tại của channel cho caller không có quyền. Vì vậy, không coi mã này là bằng chứng chắc chắn rằng channel đã bị xóa.

Các lỗi khác cũng cần được phân loại:

| Mã lỗi/nhóm | Khả năng | Hành động |
|---|---|---|
| missing_scope | Token thiếu scope của method | Xác định scope tối thiểu, cập nhật app và authorize lại installation |
| invalid_auth / token_revoked | Token sai hoặc đã bị thu hồi | Dừng retry gửi, refresh/reauthorize theo cấu hình |
| is_archived | Channel đã lưu trữ | Chọn destination đang hoạt động hoặc yêu cầu owner khôi phục |
| restricted_action | Workspace policy không cho phép thao tác | Nhờ admin/owner xem policy và quyền app |
| ratelimited / HTTP 429 | Request vượt giới hạn | Tôn trọng Retry-After và retry có lịch |
| team_access_not_granted hoặc lỗi context tương tự | Token/app không có quyền trong workspace context | Kiểm tra installation và quyền tổ chức |

Mã lỗi chính xác phụ thuộc Slack method và loại token. Ghi nhận response.error, HTTP status và request ID nếu có; không biến mọi lỗi thành “private channel không hỗ trợ”.

## 8. Quy trình chẩn đoán theo thứ tự

Thực hiện các bước theo trình tự để khoanh vùng nguyên nhân:

1. **Xác nhận method và transport:** request đang gọi chat.postMessage bằng Web API hay gửi tới Incoming Webhook?
2. **Xác nhận installation:** token thuộc đúng app, team/workspace và tenant.
3. **Xác nhận channel ID:** channel ID được lấy từ đúng workspace, không chỉ dựa trên channel name.
4. **Kiểm tra membership:** bot đã được thêm vào private channel chưa?
5. **Kiểm tra scope:** token có chat:write; nếu method đọc metadata thì có scope tương ứng.
6. **Kiểm tra installation version:** scope mới đã được cấp cho token hiện tại chưa?
7. **Kiểm tra channel state:** channel có bị archive, bị xóa, bị giới hạn bởi policy hoặc thuộc Slack Connect context khác không?
8. **Gửi test message:** dùng nội dung vô hại, ghi lại response và Slack request ID nếu có.
9. **Xác minh retry policy:** lỗi quyền/membership không được retry liên tục như lỗi mạng tạm thời.

Mỗi bước nên có log cấu trúc với installation ID nội bộ, team ID đã được phép ghi log, channel ID, method, error code và correlation ID. Tuyệt đối không ghi token, Authorization header hoặc webhook URL.

## 9. Kiểm tra scope đã thực sự được cấp

Thêm scope trong cấu hình Slack app không tự động cập nhật token đã được cấp trước đó. Sau khi thay đổi OAuth scopes, workspace installation thường cần authorize lại/reinstall theo quy trình Slack để token nhận quyền mới.

Quy trình:

1. Xác định method đang thất bại và scope tối thiểu mà method yêu cầu.
2. Kiểm tra scope hiện tại từ OAuth installation record hoặc response auth/permission phù hợp.
3. Thêm scope cần thiết vào đúng nhóm Bot Token Scopes hoặc User Token Scopes trong Slack app configuration.
4. Chạy OAuth authorize flow để workspace admin/người được phép chấp thuận quyền mới.
5. Lưu token và scope response mới vào đúng installation.
6. Tăng credential/config version và invalidate cache client cũ nếu cần.
7. Xác nhận installation vẫn active và bot membership trong private channel vẫn hợp lệ.
8. Gửi test message.

Không xin tất cả scope đọc/ghi private channel để xử lý một lỗi post message. Nếu bot chỉ cần gửi message và có thể được mời vào channel, ưu tiên quyền tối thiểu cho chat.postMessage cùng membership cần thiết.

## 10. chat:write.public không mở private channel

Scope chat:write.public thường gây hiểu nhầm trong tình huống public channel hoạt động. Scope này cho phép bot gửi tới public channel mà bot chưa tham gia theo chính sách Slack. Nó không cho bot đọc hoặc gửi tới private channel mà bot không được thêm vào.

Ví dụ:

| Channel | Bot là member? | Scope | Kết quả mong đợi |
|---|---:|---|---|
| Public channel A | Không | chat:write.public | Có thể gửi nếu các điều kiện khác hợp lệ |
| Public channel B | Có | chat:write | Có thể gửi nếu token và channel hợp lệ |
| Private channel C | Không | chat:write.public | Không có quyền truy cập; cần thêm bot vào channel |
| Private channel C | Có | chat:write | Có thể gửi nếu installation và policy hợp lệ |

Không thêm chat:write.public với hy vọng sửa lỗi private channel. Scope đó không thay membership và không mở rộng private-channel visibility.

## 11. Incoming Webhook có giới hạn destination riêng

Nếu sender dùng Incoming Webhook, URL webhook thường được liên kết với channel được chọn trong quá trình cài đặt. Một webhook được cấp cho channel công khai không thể được dùng như một token tổng quát để chọn bất kỳ private channel nào bằng cách thay trường channel trong payload.

Với webhook:

- Xác nhận webhook URL thuộc installation và destination mong muốn.
- Xác nhận channel được chọn khi authorize Incoming Webhook.
- Nếu cần gửi tới private channel khác, cấu hình một webhook/destination được cấp cho channel đó theo quy trình Slack hỗ trợ, hoặc chuyển sang Web API với bot token đã được mời vào channel.
- Không cố override destination bằng cách thêm channel ID vào JSON nếu Incoming Webhook không hỗ trợ trường đó trong cấu hình hiện tại.
- Không ghi webhook URL vào log hoặc exception.

Nếu ứng dụng cần thread reply, cập nhật message hoặc định tuyến động tới nhiều private channel, Web API thường phù hợp hơn Incoming Webhook. Dù dùng Web API, bot vẫn cần được mời vào từng private channel đích.

## 12. Slack Connect và Enterprise Grid

Private channel có thể là channel nội bộ hoặc shared channel qua Slack Connect. Trong Slack Connect, người dùng của workspace này có thể nhìn thấy channel được chia sẻ nhưng điều đó không có nghĩa app của workspace này có quyền gửi vào mọi context của channel.

Kiểm tra:

- Channel thuộc team/workspace nào?
- Installation của app được cài trong workspace nào?
- Bot có được thêm vào channel shared theo chính sách của các tổ chức tham gia không?
- Workspace bên ngoài có policy chặn app hoặc giới hạn quyền tích hợp không?
- Event/destination có team ID và enterprise context phù hợp không?

Với Enterprise Grid, không chỉ dựa vào enterprise ID. Channel cụ thể vẫn thuộc một team/workspace context; dùng đúng channel ID và installation có quyền truy cập. Nếu app được cài ở cấp enterprise, tuân thủ yêu cầu team context của method và cấu hình app. Không giả định token enterprise có thể gửi tới mọi private channel trong tổ chức.

## 13. Ví dụ Java: gửi và phân loại lỗi

Sender nên giữ channel ID đã được resolve, gọi Web API bằng token của installation và phân loại response thay vì chỉ log một exception chung.

    public SlackSendResult sendToChannel(
        MethodsClient methods,
        String channelId,
        String text
    ) {
        ChatPostMessageResponse response = methods.chatPostMessage(request ->
            request.channel(channelId).text(text)
        );

        if (response.isOk()) {
            return SlackSendResult.sent(
                response.getChannel(),
                response.getTs()
            );
        }

        String error = response.getError();
        return switch (error) {
            case "not_in_channel", "channel_not_found" ->
                SlackSendResult.blocked("CHANNEL_ACCESS_REQUIRED");
            case "missing_scope" ->
                SlackSendResult.blocked("SCOPE_REQUIRED");
            case "invalid_auth", "token_revoked" ->
                SlackSendResult.blocked("CREDENTIAL_REAUTH_REQUIRED");
            case "is_archived" ->
                SlackSendResult.failed("CHANNEL_ARCHIVED");
            default ->
                SlackSendResult.failed("SLACK_API_ERROR");
        };
    }

Đây là ví dụ rút gọn. Tên enum, response class và error accessor phụ thuộc phiên bản Slack Java SDK; kiểm tra cả HTTP status và response body theo SDK đang dùng. Một số lỗi rate limit được thể hiện ở HTTP layer/response header thay vì nhánh error đơn giản như trên. Không log token hoặc raw request.

Nếu SDK ném exception khi nhận HTTP error, adapter cần bắt đúng loại exception, đọc status/Retry-After và chuẩn hóa lỗi. Không retry channel_not_found, not_in_channel, missing_scope hoặc token_revoked theo exponential backoff thông thường; cần sửa cấu hình hoặc membership trước.

## 14. Ví dụ kiểm tra membership và test gửi

Có thể xây một diagnostic service chỉ chạy theo yêu cầu quản trị, không tự động gọi liên tục:

    public PrivateChannelDiagnostic diagnose(
        MethodsClient methods,
        String channelId
    ) {
        ConversationsInfoResponse response =
            methods.conversationsInfo(request -> request.channel(channelId));

        if (!response.isOk()) {
            return PrivateChannelDiagnostic.fromError(response.getError());
        }

        SlackChannel channel = response.getChannel();
        return new PrivateChannelDiagnostic(
            channel.getId(),
            channel.getName(),
            channel.isMember(),
            "CHANNEL_VISIBLE"
        );
    }

Đây là pseudo-code; accessor isMember và kiểu channel có thể khác theo phiên bản SDK. Diagnostic service cần kiểm tra response nullability và quyền đọc metadata. Nếu conversations.info không trả channel do bot không có quyền, kết quả nên là ACCESS_UNKNOWN_OR_DENIED, không khẳng định channel không tồn tại.

Sau khi owner thêm bot, chạy test message với nội dung rõ ràng như “Kiểm tra tích hợp Slack — vui lòng bỏ qua”. Không gửi thông tin khách hàng hoặc dữ liệu nhạy cảm. Xác nhận message xuất hiện đúng private channel và delivery record ghi đúng installation/channel ID.

## 15. Không tự động retry lỗi membership hoặc scope

Retry chỉ hữu ích khi lỗi có khả năng tự hết. Private channel membership và OAuth scope là trạng thái cấu hình; gửi lại cùng request không làm bot trở thành thành viên.

| Lỗi | Retry tự động? | Việc cần làm |
|---|---|---|
| not_in_channel | Không | Yêu cầu channel member thêm bot |
| channel_not_found | Không retry mù | Kiểm tra channel ID, workspace và quyền nhìn thấy |
| missing_scope | Không | Cấp scope tối thiểu và authorize lại |
| token_revoked / invalid_auth | Không với token hiện tại | Refresh hoặc reauthorize theo chế độ OAuth |
| is_archived | Không | Chọn channel đang hoạt động hoặc xử lý archive |
| HTTP 429 | Có, sau Retry-After | Lên lịch retry và giới hạn tốc độ |
| HTTP 5xx / timeout | Có giới hạn | Backoff có jitter, đối soát nếu kết quả không rõ |

Khi destination bị block, lưu trạng thái như BLOCKED_MEMBERSHIP hoặc REAUTH_REQUIRED, phát cảnh báo cho owner tích hợp và giữ delivery theo policy. Khi membership/scope được sửa, có thể cho phép operator retry hoặc scheduler tiếp tục các delivery còn hạn. Không retry vô hạn vì sẽ làm queue đầy và tạo log noise.

## 16. Kiểm thử tái hiện lỗi public thành công, private thất bại

Một bộ test nhỏ có thể tái hiện đúng tình huống:

| Fixture | Membership | Scope | Kết quả |
|---|---|---|---|
| Public channel A | Bot chưa tham gia | chat:write.public | Send thành công theo policy Slack |
| Private channel B | Bot chưa tham gia | chat:write.public | Bị từ chối truy cập |
| Private channel B | Bot chưa tham gia | chat:write | Bị từ chối truy cập |
| Private channel B | Bot đã tham gia | chat:write | Send thành công nếu các điều kiện khác hợp lệ |
| Private channel B | Bot đã tham gia | Thiếu chat:write | missing_scope hoặc lỗi quyền tương ứng |
| Private channel B | Bot đã tham gia nhưng token workspace khác | Không khớp installation | Không tìm thấy/không có quyền |

Trong mock test, mô phỏng cả channel_not_found và not_in_channel vì Slack có thể trả kết quả khác nhau tùy khả năng nhìn thấy channel. Test phải xác nhận sender không fallback sang token của tenant khác.

## 17. Kiểm thử OAuth scope upgrade

Thêm scope vào Slack app config không có nghĩa token đang chạy tự nhận scope đó. Cần kiểm tra toàn bộ vòng authorize lại:

- Trước upgrade, installation thiếu scope và sender phân loại missing_scope.
- OAuth authorize flow yêu cầu scope mới tối thiểu.
- Callback xác minh state và đổi code.
- Installation lưu scope mới cùng credential đúng workspace.
- Secret được cập nhật và cache client được invalidate khi cần.
- Request mới dùng credential/version mới.
- Destination vẫn thuộc đúng installation.
- Delivery cũ chỉ được retry sau khi installation active và policy cho phép.

Không ghi OAuth code, client secret, bot token hoặc refresh token vào test output. Nếu scope mới không được admin chấp thuận, installation phải giữ trạng thái cần action và sender không được thử credential của workspace khác.

## 18. Runbook cho người vận hành

Khi nhận báo cáo “bot gửi được public channel nhưng private channel lỗi”, thực hiện:

1. Lấy delivery ID, installation ID, team ID, channel ID và error code.
2. Xác nhận token được resolve từ đúng installation bằng metadata an toàn; không hiển thị token.
3. Gọi auth.test để xác nhận team/bot identity.
4. Xác minh channel ID trong đúng workspace.
5. Hỏi channel owner/admin xem app/bot đã được thêm vào private channel chưa.
6. Nếu chưa, yêu cầu họ thêm bot qua Slack UI theo policy tổ chức.
7. Nếu đã là member, kiểm tra chat:write và scope cần cho method.
8. Nếu vừa thêm scope, authorize lại installation và kiểm tra scope response mới.
9. Kiểm tra channel archived, Slack Connect và Enterprise Grid context.
10. Gửi test message an toàn, kiểm tra response và xác nhận đúng channel.
11. Đưa delivery blocked vào retry có kiểm soát sau khi cấu hình được sửa.

Ghi lại nguyên nhân và cách khắc phục trong ticket/runbook nội bộ. Không ghi token, webhook URL hoặc nội dung private message vào log chẩn đoán.

## 19. Observability cho lỗi private channel

Để phân biệt lỗi membership với lỗi xác thực hoặc network, log và metric cần có trường đủ dùng nhưng không chứa secret.

Structured log có thể gồm:

- event name như slack_delivery_blocked;
- installation ID nội bộ;
- tenant key đã được phép ghi log;
- team ID và channel ID theo chính sách dữ liệu;
- transport và Slack method;
- error code đã chuẩn hóa;
- delivery ID, attempt ID và correlation ID;
- HTTP status, Slack request ID nếu có;
- trạng thái membership đã xác minh hoặc UNKNOWN.

Metric nên dùng label có cardinality thấp:

    slack_delivery_failures_total{transport="web_api",error_class="membership"}
    slack_delivery_failures_total{transport="web_api",error_class="missing_scope"}
    slack_destination_blocked_total{reason="private_channel_access"}

Không đưa channel ID, team ID, token hoặc correlation ID vào metric label. Khi cần điều tra một delivery cụ thể, tìm trong log/audit store theo delivery ID hoặc correlation ID có phân quyền.

## 20. Ví dụ tổng hợp: sửa lỗi private channel cho workspace Acme

Workspace Acme cài Slack app và bot gửi thành công tới public channel #deployments. Khi ứng dụng gửi tới private channel #support-on-call, Slack API trả channel_not_found. Ban đầu nhóm phát triển nghi ngờ thiếu scope đọc private channel và định thêm nhiều scope quản trị.

Nhóm vận hành kiểm tra auth.test bằng token thực tế của installation, xác nhận bot user và team ID đúng workspace Acme. Destination record cũng chứa channel ID đúng theo cấu hình được cung cấp. Sau đó channel owner xác nhận bot chưa được thêm vào private channel. Đây là khác biệt chính: app đã được cài vào workspace, nhưng bot chưa có membership trong channel.

Channel owner mở private channel, thêm app/bot qua phần Integrations theo policy workspace. Sau đó diagnostic request nhìn thấy channel metadata và xác nhận bot là member. Sender dùng bot token hiện tại với chat:write để gọi chat.postMessage; test message xuất hiện trong channel.

Không cần thêm chat:write.public vì scope đó chỉ phục vụ public channel. Cũng không cần cấp groups:write nếu người có quyền đã thêm bot bằng Slack UI và ứng dụng không cần quản lý channel qua API. Delivery lỗi trước đó được giữ ở trạng thái BLOCKED_MEMBERSHIP, sau khi xác nhận quyền truy cập mới được operator cho retry. Những lỗi khác như token revoked hoặc channel archived vẫn có trạng thái riêng.

Nếu cùng hệ thống phục vụ tenant khác, installation resolver tiếp tục chọn token và channel theo tenant. Việc thêm bot vào private channel Acme không làm thay đổi quyền ở workspace khác. Khi một private channel mới được cấu hình, lặp lại quy trình xác minh channel ID, membership, scope và test gửi.

## 21. Checklist xác nhận trước khi mở lại delivery

- [ ] Token thuộc đúng installation và team/workspace.
- [ ] Channel ID thuộc đúng workspace context.
- [ ] Bot đã được thêm vào private channel.
- [ ] Scope chat:write đã được cấp cho bot token.
- [ ] Nếu cần scope mới, installation đã authorize lại và lưu scope response mới.
- [ ] Channel không bị archive hoặc giới hạn bởi policy chưa xử lý.
- [ ] Slack Connect/Enterprise Grid context đã được xác minh nếu áp dụng.
- [ ] Test message gửi thành công tới đúng private channel.
- [ ] Delivery blocked được retry có kiểm soát.
- [ ] Log không chứa token, webhook URL hoặc nội dung nhạy cảm.

Khi bot gửi được public channel nhưng lỗi ở private channel, hãy kiểm tra workspace identity, channel ID và membership trước. chat:write.public không cấp quyền vào private channel; bot phải được thêm vào channel bởi người có quyền. Phân loại lỗi theo membership, scope, installation và channel state giúp sửa đúng nguyên nhân, tránh cấp quyền quá rộng và ngăn retry vô ích.
