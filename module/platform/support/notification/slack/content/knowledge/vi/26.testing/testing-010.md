# Kiểm thử tenant isolation, token rotation và ngừng gửi khi app bị gỡ

Một Slack app có thể được cài vào nhiều workspace và phục vụ nhiều tenant trong cùng một ứng dụng Java/Spring. Mỗi installation có credential, scope, channel và vòng đời riêng. Ba lỗi có thể gây ảnh hưởng lớn là dùng nhầm credential giữa tenant, tiếp tục gửi bằng token cũ sau khi token rotation và vẫn gửi notification tới workspace sau khi người quản trị gỡ app.

Kiểm thử các trường hợp này cần đi xa hơn một unit test xác nhận sender gọi được Slack API. Phải chứng minh rằng tenant A không thể dùng token hoặc destination của tenant B; token mới được lưu và sử dụng nhất quán sau refresh; và mọi delivery đang chờ đều bị chặn khi installation bị uninstall hoặc token bị revoke. Các kiểm thử nên bao gồm repository, secret store, cache, OAuth client, queue worker, race condition và đường tích hợp từ event tới Slack adapter.

    flowchart TD
        A[Test event cua tenant] --> B[Resolve installation]
        B --> C[Load credential theo installation]
        C --> D{Installation active?}
        D -->|No| E[Block delivery]
        D -->|Yes| F{Token con hieu luc?}
        F -->|No| G[Refresh token]
        G --> H[Persist token version moi]
        H --> I[Invalidate cache cu]
        F -->|Yes| J[Send Slack]
        I --> J
        J --> K[Record delivery result]
        E --> L[Audit va khong retry gui]

## 1. Mục tiêu kiểm thử và ranh giới tin cậy

Với multi-workspace installation, mỗi delivery phải được thực hiện trong đúng context đã xác thực. Context đó gồm tenant nội bộ, installation, workspace hoặc enterprise, recipient key và transport. Không dùng tên workspace hoặc tên channel làm bằng chứng định tuyến vì chúng có thể trùng hoặc thay đổi.

Ba mục tiêu chính:

1. **Tenant isolation:** một delivery chỉ lấy credential và destination của installation đã được resolve cho tenant tương ứng.
2. **Token rotation:** khi Slack cấp access token và refresh token mới, hệ thống lưu phiên bản mới, loại bỏ cache cũ và không tiếp tục dùng refresh token đã bị thay thế.
3. **Uninstall/revoke enforcement:** khi app bị gỡ hoặc token bị thu hồi, không có delivery mới nào được gửi bằng installation đó; job đang chờ phải được chặn hoặc xử lý theo policy rõ ràng.

Phạm vi kiểm thử gồm:

- OAuth callback và installation registry.
- Repository truy vấn installation/destination.
- Secret manager adapter và token provider.
- Cache client/token.
- Worker và delivery queue.
- Handler cho sự kiện uninstall hoặc revoke.
- Slack Web API/Incoming Webhook adapter.
- Audit log, metric và trạng thái delivery.

Không cần dùng workspace production hoặc credential thật trong test tự động. Dùng fixture giả, mock server và workspace phát triển riêng cho kiểm thử contract/end-to-end.

## 2. Mô hình dữ liệu cần kiểm thử

Mỗi lần cài app nên có một installation ID nội bộ ổn định. Metadata có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| installation_id | Định danh installation nội bộ |
| tenant_id | Tenant sở hữu tích hợp trong hệ thống của ứng dụng |
| app_id | Slack app ID |
| team_id | Workspace ID khi installation gắn với workspace |
| enterprise_id | Enterprise ID nếu có |
| bot_user_id | Bot user của installation |
| status | ACTIVE, DISABLED, UNINSTALLED, REVOKED hoặc REAUTH_REQUIRED |
| credential_version | Phiên bản credential hiện tại |
| access_token_secret_ref | Tham chiếu access token trong secret store |
| refresh_token_secret_ref | Tham chiếu refresh token nếu token rotation bật |
| access_token_expires_at | Thời điểm access token hết hạn |
| scopes | Scope thực tế Slack đã cấp |
| installed_at / updated_at | Dấu thời gian vòng đời |

Destination được lưu riêng, gắn với installation:

| Trường | Ý nghĩa |
|---|---|
| destination_id | Định danh mapping |
| installation_id | Installation sở hữu destination |
| recipient_key | Khóa người nhận logic, ví dụ support-on-call |
| channel_id | Channel ID đích nếu dùng Web API |
| transport | WEB_API hoặc INCOMING_WEBHOOK |
| secret_ref | Tham chiếu webhook URL nếu dùng webhook |
| enabled | Destination có được phép dùng hay không |

Delivery cần giữ installation đã resolve tại thời điểm tạo:

| Trường | Ý nghĩa |
|---|---|
| delivery_id | Định danh một lần giao tới recipient |
| tenant_id | Tenant nguồn |
| installation_id | Installation được chọn |
| workspace_id | Team/enterprise context đã xác minh |
| recipient_key | Recipient logic |
| status | PENDING, SENDING, SENT, RETRY_WAIT, BLOCKED hoặc FAILED |
| attempt_count | Số lần thử |
| last_error | Mã lỗi đã chuẩn hóa |

Các bảng có thể dùng foreign key tới installation và unique constraint phù hợp. Nếu cho phép một tenant cài cùng app ở nhiều workspace, không giả định tenant ID một-một với installation ID. Nếu dùng Enterprise Grid, xử lý rõ trường hợp team ID có thể vắng mặt trong một số context; không tự thay bằng tên workspace.

## 3. Thiết kế fixture cho ít nhất hai tenant

Test tenant isolation cần ít nhất hai tenant và hai installation có token/destination khác nhau. Nếu chỉ tạo một tenant, test có thể pass dù code đang dùng một global token.

Fixture mẫu:

| Thuộc tính | Tenant A | Tenant B |
|---|---|---|
| tenant_id | tenant-a | tenant-b |
| installation_id | inst-a | inst-b |
| team_id | T_A | T_B |
| bot token secret ref | secret/slack/inst-a/bot | secret/slack/inst-b/bot |
| bot token giả | ACCESS_TOKEN_A_TEST | ACCESS_TOKEN_B_TEST |
| recipient key | support-on-call | support-on-call |
| channel_id | C_A_SUPPORT | C_B_SUPPORT |
| transport | WEB_API | WEB_API |

Hai tenant cố ý dùng cùng recipient key và có thể cùng channel display name, nhưng channel ID và credential khác nhau. Điều này giúp phát hiện code vô tình lookup theo tên channel hoặc recipient key toàn cục mà bỏ qua installation.

Secret giả chỉ dùng trong test và không có quyền truy cập Slack. Không ghi token fixture ra console hoặc report test nếu không cần. Có thể dùng sentinel như TOKEN_A và TOKEN_B trong mock, nhưng vẫn phải kiểm tra log không chứa giá trị đó.

## 4. Kiểm thử tenant isolation ở repository

Repository phải truy vấn destination trong phạm vi installation đã xác định. Một truy vấn chỉ lọc theo recipient key có thể trả destination của tenant khác nếu key giống nhau.

Các test cần bao gồm:

- Tìm installation theo tenant trả đúng installation active.
- Tìm destination theo installation ID và recipient key trả đúng channel.
- Tenant A không thể đọc destination gắn với installation B.
- Cùng recipient key tồn tại ở A và B nhưng không trộn kết quả.
- Installation đã DISABLED/UNINSTALLED không được trả về như active.
- Workspace/enterprise context không khớp thì lookup thất bại rõ ràng.
- Không tìm thấy mapping thì trả lỗi INSTALLATION_MISSING hoặc DESTINATION_MISSING, không fallback sang record đầu tiên.

Ví dụ repository query:

    Optional<SlackDestination> findEnabledByInstallationIdAndRecipientKey(
        String installationId,
        String recipientKey
    );

Test nên seed dữ liệu cho cả hai tenant trong cùng database test để chứng minh filter thực sự cô lập. Dùng H2 hoặc Testcontainers tùy mức độ phụ thuộc vào SQL dialect, transaction và unique constraint. Nếu logic phụ thuộc row-level security hoặc database-specific upsert, ưu tiên Testcontainers với cùng loại database như production.

## 5. Kiểm thử sender không dùng nhầm token

Mock credential provider và Slack client factory để quan sát token được chọn. Khi gửi event tenant A, chỉ token của inst-a được phép đi vào Web API client. Khi gửi event tenant B, chỉ token của inst-b được phép đi vào client tương ứng.

Ví dụ kiểm thử theo ý tưởng:

    @Test
    void tenantAUsesOnlyInstallationATokenAndChannel() {
        when(installationService.requireActiveForTenant("tenant-a"))
            .thenReturn(installationA);
        when(destinationResolver.requireEnabled("inst-a", "support-on-call"))
            .thenReturn(destinationA);
        when(credentialProvider.botToken("inst-a"))
            .thenReturn("ACCESS_TOKEN_A_TEST");

        sender.send("tenant-a", "support-on-call", "test message");

        verify(methodsClientFactory).forInstallation("inst-a", "ACCESS_TOKEN_A_TEST");
        verify(webApiA).chatPostMessage(argThat(request ->
            request.channel().equals("C_A_SUPPORT")
        ));
        verifyNoInteractions(webApiB);
    }

Đây là ví dụ cấu trúc; builder/request type thực tế phụ thuộc phiên bản Slack Java SDK và abstraction trong dự án. Nếu client factory cache client, kiểm tra cache key bao gồm installation ID và credential version. Không dùng tenant ID đơn lẻ nếu một tenant có nhiều installation.

Test âm quan trọng:

- Event tenant A nhưng payload cố chỉ định installation B: server phải bỏ qua hoặc từ chối trường không đáng tin.
- Destination B được truyền vào sender cùng installation A: validation phải thất bại.
- Installation A inactive: không gọi credential provider hoặc Slack client.
- Secret store trả lỗi cho A: không fallback sang token B.
- Token A bị revoke: không thử lại bằng token mặc định của app hoặc user token khác.

## 6. Kiểm thử cache và cô lập credential

Cache có thể gây lỗi tenant isolation ngay cả khi repository đúng. Ví dụ cache key chỉ dùng recipient key support-on-call, khiến request tenant B nhận channel hoặc client đã cache cho tenant A.

Cache key nên bao gồm:

- installation ID;
- credential version hoặc secret version;
- loại credential/client;
- nếu cần, Slack app ID hoặc workspace context.

Không dùng token plaintext làm cache key hoặc log key. Khi credential version thay đổi, cache entry cũ phải bị invalidate hoặc không còn được chọn cho request mới.

Test cache:

1. Resolve client cho inst-a và inst-b; xác nhận hai client không dùng chung credential.
2. Gửi lại request cho inst-a; cache hit phải vẫn trỏ đúng version của inst-a.
3. Tăng credential version của inst-a; request mới phải nhận client/token mới.
4. Invalidate inst-a không làm mất hoặc thay credential của inst-b.
5. Uninstall inst-a; mọi cache entry liên quan phải bị loại khỏi đường gửi.
6. Cache miss khi secret store lỗi phải trả lỗi; không trả một entry khác tenant.

Nếu cache là distributed, test cả serialization và invalidation event. Nếu cache là local trong mỗi replica, test rằng mọi replica nhận được thay đổi version hoặc kiểm tra trạng thái installation trước khi gửi. TTL đơn thuần có thể để token cũ tồn tại quá lâu sau uninstall.

## 7. Token rotation: vòng đời và dữ liệu phải thay đổi

Khi Slack app bật token rotation, access token có thời hạn và refresh token được dùng để lấy access token mới. Slack trả metadata thời hạn cùng credential mới trong response OAuth; ứng dụng cần dựa vào giá trị response và cấu hình hiện hành, không hardcode thời gian hết hạn theo giả định.

Một lần refresh thành công có thể thay cả access token và refresh token. Hệ thống cần:

1. Claim quyền refresh cho installation.
2. Đọc refresh token hiện tại từ secret store.
3. Gọi OAuth token endpoint với grant type refresh token.
4. Kiểm tra response và các trường bắt buộc.
5. Lưu access token mới, refresh token mới và expiry metadata.
6. Tăng credential version.
7. Cập nhật installation pointer/metadata một cách nhất quán.
8. Invalidate client cache cũ.
9. Cho request mới dùng credential version mới.

Không tiếp tục dùng refresh token cũ sau khi Slack đã cấp refresh token thay thế. Không đánh dấu rotation thành công chỉ vì endpoint trả HTTP 200; cần kiểm tra response hợp lệ và lưu credential mới thành công.

## 8. Kiểm thử refresh token request và response

Dùng mock HTTP server hoặc mock OAuth client để xác nhận request có đúng grant type, client ID, client secret và refresh token của installation đang refresh. Không gọi OAuth thật trong unit test.

Các trường hợp response cần kiểm tra:

- Thành công với access token mới, refresh token mới và expiry metadata hợp lệ.
- HTTP 200 nhưng body báo lỗi hoặc thiếu token bắt buộc.
- Refresh token invalid/revoked.
- Client secret sai.
- HTTP 429 hoặc 5xx.
- Timeout trước khi nhận response.
- Response hợp lệ nhưng secret store/database không lưu được token mới.
- Response có expiry metadata không hợp lệ hoặc đã hết hạn.

Không giả định mọi Slack OAuth response có cùng các trường ở mọi chế độ. Khi token rotation được bật, validate các trường được Slack yêu cầu cho chế độ đó. Nếu app không bật rotation, không chạy refresh flow hoặc yêu cầu refresh token giả.

Ví dụ body response giả:

    {
      "ok": true,
      "access_token": "xoxb-new-access",
      "refresh_token": "xoxe-new-refresh",
      "expires_in": 43200,
      "token_type": "bot",
      "scope": "chat:write"
    }

Các token và thời hạn trong ví dụ chỉ là dữ liệu test. Trong code production, lấy expiry từ response, lưu thời điểm hết hạn theo clock đáng tin cậy và che token trong HTTP logging/interceptor.

## 9. Kiểm thử atomic update của token

Sau refresh, access token và refresh token phải được cập nhật như một credential generation. Nếu chỉ lưu access token mới nhưng refresh token cũ, lần refresh kế tiếp có thể thất bại. Nếu chỉ lưu refresh token mới nhưng access token cũ, sender có thể tiếp tục dùng access token hết hạn.

Kiểm thử transaction/persistence:

- Hai token và expiry được lưu cùng một version.
- Nếu lưu một phần thất bại, installation không được đánh dấu rotation hoàn tất.
- Cache không được invalidated sang version chưa persist.
- Request mới chỉ lấy version đã commit.
- Secret reference mới được ghi đúng installation.
- Token của installation khác không bị thay đổi.

Nếu secret manager và database không hỗ trợ transaction phân tán, thiết kế thứ tự cập nhật có trạng thái rõ ràng. Ví dụ tạo secret version mới trước, sau đó atomically chuyển pointer trong database sang version mới; chỉ khi pointer commit mới publish invalidation. Nếu lỗi giữa chừng, giữ version cũ và version mới để reconciliation xử lý, không xóa secret cũ trước khi biết pointer nào đang hoạt động.

Token refresh có thể làm refresh token cũ không còn dùng được. Vì vậy, nếu Slack đã cấp token mới nhưng ứng dụng không thể lưu bền vững, cần đánh dấu installation cần phục hồi/reauthorization và phát cảnh báo vận hành. Không âm thầm tiếp tục retry refresh bằng token cũ rồi tạo thêm lỗi.

## 10. Kiểm thử refresh đồng thời trên nhiều replica

Hai worker có thể cùng thấy access token sắp hết hạn và cùng gọi refresh bằng một refresh token. Với rotation, request thứ hai có thể thất bại vì token đã được sử dụng hoặc thay thế.

Dùng distributed lock/lease, optimistic version hoặc single-flight theo installation. Lock key phải gắn installation ID, không phải tenant chung. Khi một worker refresh xong, worker khác đọc lại credential version mới thay vì gọi refresh lần nữa.

Test concurrency:

- Khởi chạy nhiều request cùng lúc cho một installation gần hết hạn.
- Xác nhận chỉ một refresh request được gửi trong cửa sổ lock.
- Các request còn lại đợi hoặc đọc credential version mới.
- Refresh token mới chỉ được commit một lần.
- Hai installation khác nhau có thể refresh song song.
- Lock hết hạn khi worker chết phải cho phép worker khác tiếp tục sau khi xác minh version.
- Worker cũ không được ghi đè token version mới bằng response chậm hơn.

Một kỹ thuật là compare-and-set theo version:

    UPDATE slack_installation
       SET credential_version = :newVersion,
           access_token_secret_ref = :newAccessRef,
           refresh_token_secret_ref = :newRefreshRef,
           access_token_expires_at = :expiresAt
     WHERE installation_id = :installationId
       AND credential_version = :expectedVersion;

Nếu số hàng cập nhật bằng 0, một worker khác đã cập nhật version hoặc installation đã đổi trạng thái. Không ghi đè; đọc lại bản ghi và quyết định tiếp. Câu SQL chỉ minh họa, cần đảm bảo cập nhật secret pointer và trạng thái theo transaction phù hợp.

## 11. Kiểm thử cache invalidation sau rotation

Một lỗi phổ biến là refresh thành công nhưng Slack client cache vẫn giữ token cũ. Các request tiếp theo tiếp tục nhận invalid_auth dù secret store đã có token mới.

Test nên xác nhận:

- Trước refresh, factory trả client cho credential version 4.
- Refresh thành công lưu version 5.
- Cache invalidation event mang đúng installation ID và version 5.
- Request tiếp theo không dùng client version 4.
- Một request đang chạy với version 4 có thể hoàn tất hoặc thất bại; không để nó thay đổi cache về version 4.
- Refresh thất bại không xóa credential hợp lệ hiện tại.
- Uninstall luôn vô hiệu hóa client cache bất kể token còn hạn hay không.

Nếu client SDK chứa connection pool hoặc HTTP transport, lifecycle cần được quản lý. Không tạo client vô hạn mỗi lần rotation; đóng client cũ sau khi request đang chạy đã hoàn tất theo cơ chế an toàn của SDK/transport.

## 12. App bị gỡ: trạng thái installation phải đổi ngay

Khi workspace gỡ Slack app, installation không còn được phép gửi message. Ứng dụng có thể nhận sự kiện vòng đời phù hợp như app uninstall hoặc token revoked nếu đã subscribe và có quyền cần thiết; đồng thời phải xử lý lỗi xác thực từ Slack API như một tín hiệu bổ sung.

Khi xác nhận uninstall/revoke:

- Đánh dấu installation UNINSTALLED hoặc REVOKED.
- Tắt tất cả destination gắn với installation.
- Ngăn tạo delivery mới cho installation.
- Chặn worker gửi các delivery đang PENDING hoặc RETRY_WAIT.
- Hủy hoặc đánh dấu scheduled notification chưa gửi theo policy.
- Invalidate cache token/client.
- Vô hiệu hóa hoặc xóa secret theo chính sách lưu trữ.
- Ghi audit event với thời điểm, nguồn và lý do.
- Báo owner tích hợp qua kênh độc lập nếu cần hành động.

Không xóa delivery history hoặc installation metadata cần cho audit. Giữ trạng thái terminal để worker không vô tình xem installation cũ là active.

## 13. Kiểm thử handler sự kiện uninstall và revoke

Nếu dùng Events API, kiểm tra subscription và payload thực tế cho sự kiện uninstall/revoke mà ứng dụng dựa vào. Tên event và schema phải khớp tài liệu Slack hiện hành và loại installation; không suy luận chỉ từ tên event.

Test handler:

- Event hợp lệ xác định đúng team/enterprise và installation.
- Event từ workspace A không vô hiệu hóa installation B.
- Event lặp là idempotent.
- Event đến sau khi installation đã inactive không làm đổi trạng thái theo hướng active.
- Event thiếu context không được áp dụng bằng cách đoán installation.
- Database update và outbox/audit được commit nhất quán.
- Lỗi lưu trạng thái không được ACK thành công nếu transport cần retry.

Ngoài event uninstall, test trường hợp token bị revoke trước khi app uninstall event tới. Khi Slack API trả invalid_auth hoặc token_revoked, đánh dấu credential/installation cần reauthorization theo policy và ngừng retry gửi bằng token đó. Một lỗi missing_scope cần phân loại khác với uninstall: app có thể vẫn được cài nhưng thiếu quyền cho method.

## 14. Chặn delivery đã nằm trong queue

Chỉ disable destination ở database chưa đủ nếu worker đã đọc job và đang chuẩn bị gửi. Worker cần kiểm tra trạng thái installation ngay trước khi gọi Slack, không chỉ lúc tạo delivery.

Một guard có thể thực hiện:

1. Load delivery và installation.
2. Kiểm tra delivery chưa terminal và installation đang ACTIVE.
3. Kiểm tra destination vẫn enabled và thuộc installation đó.
4. Claim attempt bằng lease/optimistic lock.
5. Kiểm tra lại trạng thái installation nếu job có thể chờ lâu sau claim.
6. Gửi request với credential version hiện hành.
7. Lưu kết quả và attempt metadata.

Khi uninstall được ghi nhận, các job chưa gửi chuyển sang BLOCKED_APP_UNINSTALLED hoặc CANCELLED. Không đưa chúng vào retry queue thông thường. Nếu app được cài lại sau này, không tự động phát lại tất cả thông báo cũ; cần policy replay rõ ràng và xác định event còn hữu ích hay đã hết hạn.

## 15. Race condition giữa uninstall và request đang gửi

Không thể thu hồi một HTTP request đã được gửi tới Slack. Nếu uninstall xảy ra đúng lúc worker đang gửi, request có thể đã tới Slack trước khi trạng thái bị disable. Vì vậy, hệ thống phải phân biệt:

- Job chưa bắt đầu attempt: có thể chặn chắc chắn sau khi trạng thái inactive được commit.
- Attempt đã claim nhưng chưa gửi request: kiểm tra trạng thái lần cuối trước khi gửi.
- Request đang in-flight: không thể bảo đảm thu hồi; ghi nhận kết quả khi response tới.
- Request timeout trong lúc uninstall: kết quả UNKNOWN; không retry bằng installation inactive.
- Request hoàn tất trước uninstall: giữ trạng thái SENT và audit.

Dùng transaction/lease để serialize thay đổi trạng thái và claim attempt trong phạm vi cần thiết. Tuy nhiên, không giữ database lock mở trong lúc gọi mạng Slack. Có thể kiểm tra trạng thái ngay trước call, nhưng vẫn cần chấp nhận cửa sổ race rất nhỏ giữa lần kiểm tra và thời điểm request ra khỏi process.

Test race cần xác nhận rằng sau khi uninstall được commit, không attempt mới nào bắt đầu. Attempt đã in-flight được ghi nhận là in-flight/unknown và không được retry. Không tuyên bố có thể thu hồi message đã được Slack nhận.

## 16. Reinstall không được hồi sinh credential cũ

Khi quản trị viên cài app lại, Slack có thể cấp credential mới và scope khác. Hãy xử lý như một installation generation mới hoặc cập nhật installation theo quy tắc có version rõ ràng. Không đặt trạng thái cũ thành ACTIVE trước khi credential mới đã được lưu và xác minh.

Các test cần có:

- Reinstall tạo credential version mới.
- Secret references cũ không được dùng cho request mới.
- Destination phải được xác minh lại; không mặc định channel cũ vẫn tồn tại hoặc bot đã được mời.
- Installation mới không nhận nhầm delivery thuộc generation cũ.
- Lịch sử uninstall và reinstall được giữ trong audit.
- Pending delivery cũ không tự replay nếu chưa qua policy kiểm tra tuổi và ý nghĩa nghiệp vụ.
- Cache cũ được invalidated trước khi bật sender cho installation mới.

Nếu dùng cùng installation ID nội bộ qua reinstall, phải tăng generation/version và đảm bảo mọi delivery snapshot cũ có thể phân biệt. Nếu tạo installation ID mới, lưu quan hệ replaced_by/reinstall_of để audit. Không dùng riêng team ID làm khóa để ghi đè lịch sử credential mà không giữ version.

## 17. Kiểm thử token và secret không bị lộ

Tenant isolation không chỉ là chọn đúng token. Cần bảo đảm token không xuất hiện trong log, exception, trace, test report hoặc delivery payload.

Test security:

- Secret provider trả token cho đúng installation ID.
- Token không được serialize vào SlackDelivery hoặc event payload.
- HTTP client logging không ghi Authorization header hoặc request body OAuth chứa refresh token.
- Exception từ OAuth client được chuẩn hóa, không chứa raw response/token.
- MDC, trace attributes và metric labels không có secret.
- Cache key không chứa token plaintext.
- Secret store ACL không cho tenant A đọc secret của B.
- Webhook URL được xử lý như secret tương tự bot token.
- Test fixture chỉ dùng token giả và không dùng credential production.

Có thể dùng sentinel string trong test rồi quét captured logs:

    assertThat(capturedLogs)
        .doesNotContain("ACCESS_TOKEN_A_TEST")
        .doesNotContain("REFRESH_TOKEN_A_TEST");

Đảm bảo log appender được capture trong test và kiểm tra cả log khi lỗi, không chỉ log thành công. Không in sentinel ra console khi assertion thất bại.

## 18. Test pyramid: unit, integration và end-to-end

Không cần gọi Slack thật cho mọi test. Chia test theo phạm vi:

| Lớp test | Thành phần | Công cụ phù hợp | Mục tiêu |
|---|---|---|---|
| Unit | Resolver, token provider, lifecycle policy, delivery guard | JUnit, Mockito, AssertJ | Quy tắc chọn tenant/token/trạng thái |
| Repository integration | Query scope, unique key, transaction, optimistic lock | Testcontainers hoặc database test phù hợp | Cô lập dữ liệu và atomic update |
| HTTP contract | OAuth refresh, Web API response, webhook failure | WireMock hoặc MockWebServer | Kiểm tra request/response và lỗi |
| Worker integration | Queue, outbox, retry, cancellation | Broker container hoặc adapter test | Job không gửi sau uninstall |
| End-to-end sandbox | OAuth install, gửi test message, uninstall/reinstall | Slack development workspace | Xác minh hành vi Slack thực tế |

Giữ test unit nhanh và nhiều; test integration ít hơn nhưng bao phủ transaction, concurrency và cache; test Slack sandbox có số lượng nhỏ, chạy có kiểm soát. Không dùng workspace production để kiểm thử revoke hoặc uninstall.

## 19. Ví dụ test token rotation bằng mock OAuth server

Mock OAuth server có thể xác minh form body gửi tới endpoint token và trả response giả. Kiểm tra refresh request dùng refresh token hiện tại của installation, không phải token global.

Ví dụ pseudo-test:

    @Test
    void refreshPersistsNewAccessAndRefreshTokens() {
        oauthServer.enqueueJson("""
            {
              "ok": true,
              "access_token": "ACCESS_TOKEN_A_NEW",
              "refresh_token": "REFRESH_TOKEN_A_NEW",
              "expires_in": 43200,
              "token_type": "bot",
              "scope": "chat:write"
            }
            """);

        tokenService.refresh("inst-a");

        assertThat(secretStore.read("secret/inst-a/access"))
            .isEqualTo("ACCESS_TOKEN_A_NEW");
        assertThat(secretStore.read("secret/inst-a/refresh"))
            .isEqualTo("REFRESH_TOKEN_A_NEW");
        assertThat(installationRepository.findById("inst-a").orElseThrow()
            .credentialVersion()).isEqualTo(5);
    }

Đây là ví dụ khái niệm; helper enqueue và repository model tùy test framework. Không dùng Java text block nếu dự án chạy Java version chưa hỗ trợ; có thể dùng JSON fixture resource. Test cần xác nhận cả request body, HTTP status, response validation, secret persistence, version update và cache invalidation.

Thêm test lỗi: response OAuth hợp lệ nhưng secret store từ chối ghi. Kết quả phải là rotation chưa hoàn tất, installation không được đánh dấu dùng version mới và không được gửi bằng credential không rõ trạng thái. Tạo alert vận hành theo policy để xử lý trường hợp credential mới đã được Slack phát hành nhưng chưa lưu được.

## 20. Ví dụ test uninstall chặn worker

Một integration test có thể tạo delivery đang PENDING, sau đó chuyển installation sang UNINSTALLED rồi chạy worker:

    @Test
    void pendingDeliveryIsBlockedAfterInstallationUninstall() {
        installationRepository.save(installation("inst-a", "ACTIVE"));
        deliveryRepository.save(pendingDelivery("del-1", "inst-a"));

        lifecycleService.markUninstalled("inst-a");
        worker.process("del-1");

        assertThat(deliveryRepository.findById("del-1").orElseThrow().status())
            .isEqualTo("BLOCKED_APP_UNINSTALLED");
        verifyNoInteractions(slackApiClient);
    }

Test này xác nhận worker kiểm tra trạng thái installation tại thời điểm xử lý. Bổ sung trường hợp worker đã claim attempt trước uninstall nhưng chưa gọi API; khi trạng thái đổi, lần kiểm tra cuối phải chặn call. Với request đã in-flight, test riêng kết quả UNKNOWN và xác nhận không có retry sau khi installation inactive.

## 21. Ma trận kiểm thử tổng hợp

| Nhóm | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Tenant isolation | Tenant A gửi notification | Chỉ token và channel của installation A được dùng |
| Tenant isolation | Tenant B có cùng recipient key | Không nhận destination của A |
| Tenant isolation | Client truyền installation ID khác tenant | Request bị từ chối hoặc trường không tin cậy bị bỏ qua |
| Tenant isolation | Secret store của A lỗi | Không fallback sang token B |
| Cache | Cache hit cho installation B | Client B và credential version B được trả về |
| Cache | Credential version tăng | Client cũ bị invalidated |
| Rotation | Refresh thành công | Access/refresh token và expiry được lưu cùng version |
| Rotation | Refresh token invalid | Installation cần reauthorization; không retry vô hạn |
| Rotation | Hai worker refresh cùng lúc | Chỉ một refresh thành công được commit |
| Rotation | Persist token mới thất bại | Không đánh dấu rotation hoàn tất; phát cảnh báo |
| Uninstall | Event app uninstall hợp lệ | Installation inactive và destination disabled |
| Revoke | Slack trả token revoked | Ngừng gửi bằng credential đó |
| Queue | Delivery PENDING khi uninstall | Chuyển BLOCKED/CANCELLED; không gọi Slack |
| Race | Request đang in-flight lúc uninstall | Ghi nhận kết quả/UNKNOWN; không retry |
| Reinstall | Workspace cài app lại | Credential generation mới, không dùng secret cũ |
| Security | OAuth error chứa token | Log/exception đã được redacted |

## 22. Các kiểm thử lỗi và trạng thái cần phân biệt

Không gom mọi tình huống thành FAILED. Trạng thái riêng giúp worker quyết định có retry hay không:

| Trạng thái | Ý nghĩa | Retry gửi Slack? |
|---|---|---|
| SENT | Slack xác nhận gửi thành công | Không |
| RETRY_WAIT | Lỗi tạm thời, installation còn active | Có, theo lịch và rate limit |
| BLOCKED_APP_UNINSTALLED | App đã bị gỡ | Không |
| BLOCKED_TOKEN_REVOKED | Token bị thu hồi | Không cho tới khi reauthorize |
| REAUTH_REQUIRED | Credential/scope cần người quản trị xử lý | Không retry tự động liên tục |
| CANCELLED | Delivery bị hủy theo policy | Không |
| UNKNOWN | Không rõ Slack đã nhận request hay chưa | Đối soát trước khi thử lại |
| FAILED_PERMANENT | Payload/destination không thể tự phục hồi | Không |

Khi installation inactive, worker phải dừng retry dù attempt count còn thấp. Nếu installation được cài lại, không tự chuyển các delivery BLOCKED_APP_UNINSTALLED về RETRY_WAIT; replay cần quyết định riêng dựa trên tuổi event, recipient mapping và consent/chính sách của tenant.

## 23. Kiểm thử audit, metrics và cảnh báo vòng đời

Mỗi lần token rotation, uninstall, revoke, reinstall hoặc destination update nên tạo audit record có actor/source, installation ID, thời điểm, trạng thái trước/sau và kết quả. Audit không chứa token hoặc webhook URL.

Metrics có thể theo dõi:

- Số installation theo trạng thái ACTIVE, UNINSTALLED, REVOKED, REAUTH_REQUIRED.
- Số lần refresh thành công/thất bại theo error class.
- Số lần lock contention hoặc refresh concurrency conflict.
- Số delivery bị block do uninstall/revoke.
- Số attempt bị chặn ở send guard.
- Tuổi delivery đang blocked hoặc cần replay decision.
- Số cache invalidation và cache version mismatch.

Không dùng token, secret ref, team ID, channel ID hoặc delivery ID làm label nếu gây cardinality cao hoặc lộ metadata. Dùng label hữu hạn như operation, result và error class; chi tiết installation lưu trong log có phân quyền hoặc audit store.

Test rằng audit được ghi cả khi handler nhận event lặp, khi OAuth refresh thất bại và khi worker chặn delivery. Không để lỗi audit khiến installation vô tình active; nếu audit là yêu cầu bắt buộc, transaction lifecycle cần commit state và audit cùng nhau.

## 24. Kiểm thử sandbox và quy trình xác nhận

End-to-end test với Slack development workspace nên theo một kịch bản giới hạn:

1. Cài app vào workspace thử nghiệm A và B.
2. Xác nhận OAuth callback lưu đúng installation và scope cho mỗi workspace.
3. Gửi một message test từ tenant A và một message test từ tenant B; xác minh đúng channel.
4. Bật token rotation trên app test nếu cấu hình hỗ trợ và thực hiện refresh theo quy trình thử nghiệm.
5. Xác minh token version mới được dùng cho request tiếp theo.
6. Gỡ app khỏi workspace A.
7. Tạo hoặc giữ một delivery pending cho A; xác nhận worker không gọi Slack.
8. Xác minh workspace B vẫn gửi bình thường.
9. Cài lại app vào A và xác minh credential/destination generation mới.
10. Kiểm tra audit và delivery history giữ được toàn bộ lifecycle.

Không tự động uninstall/reinstall app trên workspace dùng chung nếu có người khác phụ thuộc vào app. Dùng workspace test riêng và thông báo rõ thời gian diễn tập. Sau test, xóa fixture, revoke credential test và kiểm tra không còn secret test trong log hoặc cache.

## 25. Ví dụ tổng hợp: hai tenant, refresh token và uninstall

Nền tảng hỗ trợ có hai tenant A và B. Mỗi tenant cài Slack app riêng. Registry lưu inst-a với team T_A, token version 4 và channel C_A; inst-b có team T_B, token version 2 và channel C_B. Cả hai cùng dùng recipient key support-on-call.

Test phát event tenant A. Resolver chọn inst-a, secret provider lấy token A và sender gọi Slack tới C_A. Test kiểm tra không có tương tác với client B. Một event tenant B được gửi tới C_B bằng token B. Dù recipient key giống nhau, mapping vẫn được giới hạn theo installation.

Sau đó access token A gần hết hạn. Token service claim lock cho inst-a, dùng refresh token A để gọi OAuth endpoint và nhận access token A mới cùng refresh token thay thế. Service lưu secret version mới, cập nhật credential version 5 và invalidate cache client version 4. Request tiếp theo của A dùng version 5; client B vẫn dùng version 2. Nhiều worker đồng thời yêu cầu refresh A chỉ tạo một refresh request.

Quản trị viên gỡ app khỏi workspace A. Lifecycle handler đánh dấu inst-a UNINSTALLED, disable C_A, invalidate cache và chặn delivery pending. Worker kiểm tra send guard trước API call nên không gửi message mới tới A. Workspace B tiếp tục hoạt động. Một request đã in-flight trước thời điểm uninstall có thể trả kết quả sau đó; hệ thống lưu attempt và không retry nếu installation đã inactive.

Khi A cài lại app, hệ thống xác nhận OAuth state, lưu credential generation mới và xác minh lại destination. Delivery cũ không tự động được replay; policy kiểm tra tuổi và ý nghĩa nghiệp vụ trước khi tạo delivery mới. Audit giữ liên kết giữa installation cũ và lần cài lại.

Bộ test này chứng minh ba thuộc tính quan trọng: credential và destination được cô lập theo installation; token rotation cập nhật bền vững và nhất quán; uninstall/revoke chặn các lần gửi tiếp theo kể cả khi delivery đã nằm trong queue. Đây là nền tảng để vận hành Slack notifications đa workspace trong Java/Spring mà không gửi chéo tenant hoặc tiếp tục dùng credential đã mất hiệu lực.
