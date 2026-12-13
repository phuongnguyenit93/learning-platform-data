# Bảo vệ `response_url`, upload URL và liên kết truy cập có thời hạn

## URL có thể là credential, không chỉ là địa chỉ

Trong tích hợp Slack, một số URL mang quyền thực hiện hành động chỉ vì người sở hữu URL biết giá trị đó. Ví dụ, `response_url` trong interaction payload cho phép ứng dụng gửi phản hồi liên quan tới tương tác; URL upload do Slack cấp cho luồng tải file cho phép gửi bytes tới một tài nguyên upload cụ thể; signed URL của hệ thống lưu trữ có thể cho phép đọc hoặc tải một file trong thời gian giới hạn.

Những URL này hoạt động như **capability URL** hoặc bearer credential. Ai có URL hợp lệ có thể sử dụng quyền mà URL đại diện trong thời hạn và phạm vi được cấp. Vì vậy, việc bảo vệ chúng cần tương tự bảo vệ token: chỉ nhận từ nguồn đáng tin cậy, giới hạn phạm vi, sử dụng đúng mục đích, tránh log/forward và để hết hạn hoặc thu hồi khi không còn cần thiết.

Trong ứng dụng Java/Spring gửi thông báo Slack, cần phân biệt ba loại URL:

| Loại URL | Được dùng để làm gì? | Định danh ổn định cần lưu |
|---|---|---|
| `response_url` | Gửi response cho một Slack interaction | Thường không cần lưu lâu dài; dùng `channel`/`ts` và installation nếu cần thao tác về sau |
| Upload URL từ `files.getUploadURLExternal` | Upload bytes của file lên Slack | Slack `file_id` sau khi hoàn tất upload |
| Signed access URL | Cho phép truy cập tài nguyên nguồn trong thời hạn nhất định | Resource ID và metadata quyền; không dùng URL đã ký làm định danh tài nguyên |

```mermaid
flowchart TD
    A[Slack interaction đã xác minh] --> B[response_url capability]
    C[Slack files.getUploadURLExternal] --> D[Upload URL tạm thời]
    E[Hệ thống lưu trữ nguồn] --> F[Signed access URL]
    B --> G[Chỉ gửi interaction response]
    D --> H[Upload bytes rồi complete upload]
    F --> I[Truy cập resource theo TTL và scope]
    G --> J[Redact, giới hạn quyền và thời gian]
    H --> J
    I --> J
```

Không được xem ba URL này là các đường dẫn thay thế cho nhau. `response_url` không phải endpoint upload file; upload URL không phải webhook để gửi message; signed URL không phải token Slack và không chứng minh người mở link có quyền nghiệp vụ.

## `response_url` là capability gắn với interaction

Slack có thể đưa `response_url` vào payload của một số interaction như button action hoặc slash command. Ứng dụng có thể POST response tới URL này để phản hồi người dùng hoặc cập nhật cách hiển thị message theo các tùy chọn Slack hỗ trợ.

Một số thuộc tính quan trọng:

- URL được Slack cấp cho một interaction cụ thể, không phải endpoint cố định của ứng dụng.
- Nó mang quyền phản hồi trong ngữ cảnh tương tác đó; không cần nhúng bot token vào URL.
- Nó có thời hạn và giới hạn sử dụng do Slack quy định; không được giả định có thể dùng vô thời hạn.
- Nó chỉ nên được dùng cho phản hồi liên quan tới interaction đã nhận.
- Không phải mọi loại payload hoặc surface đều cung cấp `response_url`.

Hãy xem toàn bộ URL, bao gồm path và query string, là secret. Không ghi nó vào log, trace, metric, exception message, analytics hoặc ticket hỗ trợ. Không đưa nó vào Block Kit, text message, browser URL hoặc response trả về cho client.

### Chỉ chấp nhận `response_url` từ payload đã xác minh

Backend chỉ nên sử dụng `response_url` sau khi:

1. Nhận raw request body và signature headers.
2. Xác minh `X-Slack-Signature` cùng timestamp bằng Signing Secret của đúng Slack app.
3. Parse interaction payload.
4. Kiểm tra `api_app_id`, workspace/enterprise context và loại interaction.
5. Xác định URL có mặt và phù hợp với loại response cần gửi.

Không nhận một `response_url` do browser, form nội bộ hoặc client API gửi lên rồi POST tới đó. Nếu backend gọi URL tùy ý từ dữ liệu người dùng, endpoint có thể trở thành SSRF proxy hoặc bị lạm dụng để gửi request tới dịch vụ ngoài.

### Kiểm tra URL đích trước khi gửi

Dù payload có chữ ký hợp lệ, vẫn nên áp dụng chính sách outbound request:

- Chỉ cho phép scheme `https`.
- Chỉ chấp nhận hostname thuộc allowlist Slack đã cấu hình cho response endpoint.
- Từ chối URL có user-info, port bất thường hoặc fragment không cần thiết.
- Không tự nối path, sửa query hoặc dựng lại URL từ từng thành phần.
- Tắt redirect tự động hoặc kiểm tra từng redirect theo cùng allowlist.
- Đặt timeout kết nối và response; giới hạn kích thước response.
- Không gửi cookie hoặc credential của hệ thống nội bộ kèm request.

Allowlist phải kiểm tra hostname chính xác hoặc theo quy tắc domain đã được thiết kế cẩn thận. Không dùng phép kiểm tra chuỗi lỏng như `host.endsWith("slack.com")`, vì tên giả có thể kết thúc bằng cùng chuỗi. Không cho phép `http`, IP loopback, IP private hoặc hostname nội bộ.

### Dùng `response_url` đúng mục đích

Một số response có thể dùng `response_type`, `replace_original` hoặc `delete_original` tùy loại interaction và hành vi Slack hỗ trợ. Hãy chỉ gửi field phù hợp với response contract; không giả định mọi interaction cho phép mọi thao tác.

Ví dụ body phản hồi dạng JSON:

```json
{
  "response_type": "ephemeral",
  "text": "Đã nhận yêu cầu. Hệ thống đang kiểm tra ticket."
}
```

Response này thông báo rằng command đã được tiếp nhận. Chỉ gửi câu “Ticket đã được nhận xử lý” sau khi hệ thống nguồn commit thành công thao tác nhận ticket. Acknowledgment kỹ thuật và kết quả nghiệp vụ vẫn là hai trạng thái khác nhau.

Nếu cần cập nhật message sau khi interaction đã được xử lý lâu hơn thời hạn của `response_url`, hãy dùng Slack Web API với installation/token phù hợp và `channel`/`ts` đã lưu. Không giữ capability URL chỉ để dùng cho workflow kéo dài.

## Không lưu `response_url` như một credential dài hạn

Thông thường, chỉ cần dùng `response_url` ngay trong request handler hoặc một tác vụ ngắn được lên lịch trong giới hạn Slack. Nếu phải chuyển việc gửi response sang worker, hãy cân nhắc liệu có thể lưu command và dùng Web API sau đó hay không.

Nếu một workflow thực sự cần giữ `response_url` tạm thời:

- Lưu mã hóa trong kho dữ liệu có quyền truy cập hạn chế.
- Gắn thời điểm hết hạn theo giới hạn Slack và đặt TTL nội bộ ngắn hơn.
- Chỉ lưu cùng interaction ID và trạng thái response cần gửi.
- Không đưa URL vào message queue công khai, dead-letter dashboard hoặc log không được bảo vệ.
- Xóa hoặc vô hiệu hóa bản lưu sau khi gửi thành công, hết hạn hoặc bị hủy.
- Không dùng một URL của interaction này để phản hồi interaction khác.

Không nên dùng database làm nơi lưu URL tạm thời nếu queue hoặc command có thể được thiết kế để chứa một trạng thái nội bộ rồi gọi Web API bằng installation đã lưu. Càng ít nơi giữ capability URL thì càng ít bề mặt bị lộ.

## Upload URL từ Slack External File Upload

Luồng upload file hiện đại của Slack dùng các bước tách biệt:

1. Gọi `files.getUploadURLExternal` với tên file và kích thước cần upload.
2. Nhận `upload_url` và `file_id`.
3. Gửi bytes của file tới đúng `upload_url` theo HTTP method, content type và quy tắc Slack cung cấp.
4. Gọi `files.completeUploadExternal` với `file_id` và thông tin chia sẻ cần thiết để hoàn tất quy trình.
5. Lưu `file_id` cùng workspace, channel/message và resource nguồn nếu upload thành công.

`upload_url` là URL tạm thời do Slack cấp cho một lần upload cụ thể. Xem URL này như secret có khả năng ghi dữ liệu. Không gửi bot token hoặc Authorization header của Web API vào upload endpoint trừ khi tài liệu method yêu cầu rõ ràng; URL upload thường đã chứa thông tin cấp quyền cần thiết.

Không tự dựng upload URL từ `file_id`, không lưu URL rồi tái sử dụng cho lần upload khác và không đưa URL vào Slack message. Dùng chính URL trả về từ response đã xác minh và gửi bytes theo hợp đồng API hiện hành.

### Không nhầm `upload_url` với `file_id`

| Giá trị | Vai trò | Cách quản lý |
|---|---|---|
| `upload_url` | Capability URL tạm thời để truyền file bytes | Dùng ngay, bảo vệ như secret, không dùng làm định danh lâu dài |
| `file_id` | ID Slack của file sau khi tạo/hoàn tất | Lưu làm tham chiếu resource theo workspace |
| `permalink` hoặc private file URL | Link tới file trong Slack | Có thể yêu cầu quyền Slack; không thay thế file ID hoặc quyền truy cập |
| Source resource ID | ID file trong hệ thống nguồn | Dùng liên kết file Slack với tài liệu gốc |

Upload bytes thành công chưa chắc đồng nghĩa file đã được hoàn tất và chia sẻ vào channel. Chỉ đánh dấu `SHARED` sau khi `files.completeUploadExternal` thành công và response xác nhận kết quả. Nếu upload xong nhưng complete thất bại, lưu trạng thái trung gian để xử lý tiếp; không gửi lại file mù quáng.

### Bảo vệ upload URL trong Java/Spring

Các biện pháp cần áp dụng:

- Nhận URL trực tiếp từ response Slack sau khi xác minh `ok=true`.
- Kiểm tra scheme HTTPS và hostname nằm trong allowlist upload domain được cấu hình theo tài liệu Slack hiện hành.
- Không chấp nhận URL upload từ request người dùng hoặc metadata file không tin cậy.
- Không tự động theo redirect sang hostname không được phép.
- Không ghi URL vào log, trace hoặc exception; redact query string.
- Không lưu URL trong entity lâu dài; nếu cần phục hồi ngắn hạn, mã hóa và đặt TTL.
- Giới hạn kích thước file, loại nội dung và thời gian upload.
- Tạo file name an toàn; không dùng path do người dùng nhập để ghi file tùy ý lên máy chủ.
- Xóa file tạm local sau khi upload hoặc khi tác vụ thất bại theo retention đã định.

Ví dụ luồng gọi API trong Java (mã giả rút gọn):

```java
ExternalUploadTarget target = slackGateway.getUploadUrl(
    safeFileName,
    fileSize
);

uploadUrlPolicy.validate(target.uploadUrl());
uploadClient.uploadBytes(target.uploadUrl(), fileBytes, contentType);

CompleteUploadResult completed = slackGateway.completeUpload(
    target.fileId(),
    channelId,
    initialComment
);

if (!completed.ok()) {
    deliveryRepository.markUploadNeedsCompletion(deliveryId, target.fileId());
    return;
}

deliveryRepository.markFileShared(deliveryId, target.fileId());
```

`uploadClient` nên là HTTP client riêng với chính sách egress, timeout, redirect và logging phù hợp. Không tái sử dụng một client tự động gắn bot token vào mọi host nếu client đó có thể gửi token tới upload domain. `target.uploadUrl()` không được xuất ra log hoặc exception text.

## Signed URL và liên kết truy cập có thời hạn

Ứng dụng có thể tạo signed URL tới file hoặc trang tài liệu trong hệ thống nguồn để người nhận mở từ Slack. Signed URL thường chứa chữ ký và thông tin hết hạn; người có URL có thể truy cập tài nguyên trong phạm vi được ký mà không cần đăng nhập lại.

Điều đó khiến signed URL cũng là bearer capability. Nếu một channel có nhiều thành viên, mọi người nhìn thấy URL đều có thể chia sẻ tiếp URL cho người khác. Slack message có thể tồn tại lâu hơn TTL của link; người nhận mở muộn sẽ gặp link hết hạn.

### Ưu tiên canonical link có xác thực

Với ticket, incident hoặc tài liệu nhạy cảm, lựa chọn an toàn thường là link canonical tới ứng dụng nguồn:

```text
https://support.example.com/tickets/SUP-4821
https://docs.example.com/incidents/INC-2048/runbook
```

Người dùng đăng nhập qua SSO, sau đó backend kiểm tra quyền trên đối tượng và tenant. Link không mang quyền truy cập chỉ vì người dùng có nó. Cách này phù hợp với Slack channel có nhiều người và message được lưu lâu dài.

Chỉ dùng signed URL khi có yêu cầu truy cập tạm thời không cần phiên đăng nhập, ví dụ một file export ngắn hạn được chia sẻ với một nhóm người nhận đã được phê duyệt. Không dùng signed URL để né quy trình xác thực của hệ thống nguồn.

### Giới hạn scope của signed URL

Một signed URL nên được giới hạn tối đa theo các thuộc tính sau:

- Một resource cụ thể, không phải toàn bộ bucket hoặc thư mục.
- Một HTTP method cần thiết, thường là GET cho tải xuống.
- Thời hạn ngắn phù hợp với tác vụ.
- Quyền tối thiểu: chỉ đọc, không cho upload/delete nếu không cần.
- Content disposition và content type phù hợp để tránh trình duyệt thực thi nội dung ngoài ý muốn.
- Tenant/resource owner được kiểm tra trước khi tạo URL.
- Có cơ chế thu hồi hoặc vô hiệu hóa nếu storage provider hỗ trợ; nếu không, thời hạn ngắn là lớp giới hạn quan trọng.

Không tạo signed URL có quyền ghi chỉ để cho phép người nhận tải file. Không cấp quyền trên prefix hoặc bucket rộng khi người nhận chỉ cần một object.

### TTL và thời gian message tồn tại

TTL cần dựa trên thời gian người nhận thực sự cần truy cập, mức độ nhạy cảm và khả năng phát hành lại link. TTL càng dài, khoảng thời gian URL bị lộ có thể bị khai thác càng lớn.

Hãy cân nhắc:

| Tình huống | Cách chọn link |
|---|---|
| Cảnh báo ticket trong channel vận hành lâu dài | Canonical URL yêu cầu đăng nhập và kiểm tra quyền |
| File tạm cho một cuộc điều tra đang diễn ra | Signed URL ngắn hạn, chỉ đọc, gắn với một file |
| Báo cáo có dữ liệu nhạy cảm được gửi tới nhóm nhỏ | Cân nhắc portal có SSO; nếu buộc dùng signed URL, xác định rõ audience và TTL ngắn |
| Người nhận cần truy cập sau nhiều ngày | Canonical link; không dựa vào URL ký sắp hết hạn |
| Message được chuyển tiếp ra ngoài channel | Không giả định người nhận ngoài channel được phép dùng signed URL |

Không hứa với người dùng rằng signed URL “chỉ người nhận trong Slack mới mở được” nếu URL không có ràng buộc danh tính. Khi URL là bearer capability, người được chuyển tiếp link có thể sử dụng nó cho tới khi hết hạn hoặc bị thu hồi.

## Rủi ro rò rỉ qua Slack, log và browser

URL nhạy cảm có thể bị lộ ở nhiều vị trí ngoài message body:

- Slack message history và thread replies.
- Link preview/unfurl do Slack hiển thị hoặc xử lý.
- Application log, reverse proxy access log và tracing span.
- Error tracker ghi exception có chứa request URI.
- Browser history, clipboard và ảnh chụp màn hình.
- HTTP `Referer` khi trang đích tải tài nguyên bên thứ ba.
- Analytics, monitoring hoặc link scanner của tổ chức.
- Queue dashboard, dead-letter queue và bản backup database.

### Unfurl và link preview

Slack có thể tạo preview cho link tùy loại message, domain và cấu hình. Không đưa capability URL vào message nếu không cần. Với message có link nhạy cảm, có thể tắt unfurl bằng các tùy chọn method phù hợp như `unfurl_links` và `unfurl_media`; kiểm tra hành vi của method đang dùng.

Tắt unfurl chỉ giảm một số hoạt động preview và cách hiển thị; nó không làm URL trở nên bí mật nếu URL vẫn xuất hiện trong message. Không dựa vào việc Slack không hiển thị preview để bảo vệ signed URL.

### Logging và tracing

Không log toàn bộ URL trong request line hoặc exception. Nhiều HTTP client và reverse proxy mặc định ghi URI đầy đủ, gồm query string. Cần cấu hình redact cho các trường như `response_url`, `upload_url`, `X-Amz-Signature`, `X-Amz-Credential`, `token`, `sig`, `signature`, `expires` và các tham số tương đương.

Thay vì log URL, ghi metadata an toàn:

- Loại capability: `SLACK_RESPONSE`, `SLACK_UPLOAD` hoặc `SIGNED_RESOURCE_LINK`.
- Resource/delivery ID nội bộ.
- Host đã chuẩn hóa nếu cần chẩn đoán.
- Thời điểm hết hạn và kết quả sử dụng.
- Correlation ID và trạng thái thao tác.

Không ghi hash ngắn của URL nếu hash đó có thể dùng để đối chiếu hoặc dò tìm capability trong hệ thống log. Nếu cần fingerprint để correlation, dùng HMAC với khóa logging riêng và giới hạn quyền truy cập.

### Referrer và trang đích

Trang web có signed URL nên đặt `Referrer-Policy` phù hợp, ví dụ `no-referrer`, để tránh gửi URL chứa chữ ký tới domain bên thứ ba qua header Referer. Không tải script, image hoặc analytics không cần thiết trên trang hiển thị URL nhạy cảm.

Không redirect từ signed URL sang host không tin cậy. Nếu cần chuyển sang canonical page, loại bỏ capability khỏi URL đích sau khi xác minh và tránh giữ query signature trong redirect chain hoặc client-side telemetry.

## Quản lý TTL, thu hồi và trạng thái trong ứng dụng

Ứng dụng nên theo dõi thời hạn capability mà không lưu nội dung URL trong bảng nghiệp vụ. Ví dụ metadata nội bộ:

| Trường | Mục đích |
|---|---|
| `capability_id` | ID nội bộ của lần cấp quyền |
| `capability_type` | `SLACK_RESPONSE`, `SLACK_UPLOAD`, `SIGNED_LINK` |
| `resource_id` | Resource hoặc interaction liên quan |
| `audience_policy` | Nhóm người nhận được phép |
| `expires_at` | Thời điểm hết hạn theo UTC |
| `status` | `ACTIVE`, `USED`, `EXPIRED`, `REVOKED` |
| `secret_ref` | Tham chiếu secret store nếu buộc phải giữ URL mã hóa |
| `created_at` | Thời điểm cấp |

Không phải capability nào cũng cần lưu record. Với `response_url` dùng ngay, chỉ cần xử lý trong request scope. Với upload URL, lưu `file_id` và trạng thái upload; tránh lưu URL. Với signed URL do ứng dụng cấp, có thể lưu metadata hoặc opaque token record để hỗ trợ thu hồi.

### Revocation

Khả năng thu hồi phụ thuộc nhà cung cấp:

- Với URL do ứng dụng tự cấp qua opaque token, có thể đánh dấu token `REVOKED` trong database và kiểm tra mỗi lần truy cập.
- Với signed URL do object storage ký trực tiếp, thường khó thu hồi riêng lẻ trước expiry nếu không thay đổi credential/policy hoặc xóa object. Thiết kế TTL ngắn và có thể rotate key/policy theo quy trình khi cần.
- Với `response_url` và upload URL của Slack, ứng dụng không kiểm soát cơ chế thu hồi nội bộ của Slack; hãy dùng đúng thời hạn, không phát tán và không tiếp tục dùng sau khi hết hạn.

Không tuyên bố URL đã bị thu hồi chỉ vì ứng dụng xóa bản sao trong database nếu URL bên ngoài vẫn có thể được dùng. Trạng thái `REVOKED` chỉ có ý nghĩa khi request truy cập được kiểm tra qua điểm kiểm soát mà ứng dụng quản lý hoặc provider xác nhận đã vô hiệu hóa.

## Ví dụ Java/Spring: tạo link truy cập có thời hạn

Nên đóng gói việc tạo signed URL trong service riêng để policy TTL, resource scope và audit được áp dụng nhất quán. Ví dụ dưới đây mô tả interface, không gắn với một cloud provider cụ thể:

```java
public record TemporaryResourceLink(
    URI uri,
    Instant expiresAt,
    String resourceId
) {}

public interface ResourceLinkSigner {
    TemporaryResourceLink createReadLink(
        String tenantId,
        String resourceId,
        Duration ttl
    );
}
```

Implementation cần:

1. Tải resource metadata từ hệ thống nguồn bằng tenant và resource ID.
2. Kiểm tra actor/notification policy có quyền chia sẻ resource tới audience Slack đã chọn.
3. Giới hạn TTL theo policy server-side; không nhận TTL tùy ý từ client.
4. Ký quyền GET trên đúng object, không ký toàn bucket.
5. Ghi audit metadata đã làm sạch và expiry.
6. Trả URL cho formatter chỉ trong phạm vi tạo message; không ghi URL vào log.

Ví dụ policy:

```java
public Duration enforceTtl(Duration requested) {
    Duration maxTtl = Duration.ofMinutes(15);
    Duration minTtl = Duration.ofMinutes(1);

    if (requested == null || requested.compareTo(minTtl) < 0) {
        return minTtl;
    }
    return requested.compareTo(maxTtl) > 0 ? maxTtl : requested;
}
```

Các giá trị 1 và 15 phút chỉ là ví dụ policy nội bộ, không phải giới hạn Slack hoặc cloud provider. Chọn TTL theo dữ liệu, audience và quy trình; nếu cần link truy cập lâu dài, dùng canonical authenticated URL.

### Không để controller tạo signed URL theo URL người dùng cung cấp

API nội bộ nên nhận `resourceId`, không nhận `targetUrl` tùy ý. Backend tra cứu object từ repository và ký URL cho đúng object. Điều này tránh open redirect, SSRF và việc ký link tới tài nguyên ngoài phạm vi tenant.

Nếu ứng dụng cần gọi URL ngoài để lấy file, dùng allowlist hostname, kiểm tra DNS/IP theo chính sách egress, chặn loopback/private/link-local và kiểm tra redirect. Không để một link trong payload Slack trở thành lệnh cho server tự tải URL.

## Xử lý hết hạn và retry

Capability URL hết hạn là kết quả dự kiến, không nhất thiết là lỗi hệ thống. Khi người dùng mở signed URL đã hết hạn, ứng dụng có thể yêu cầu họ quay lại canonical page và đăng nhập để tạo link mới theo quyền hiện tại.

Với upload URL:

- Nếu URL hết hạn trước khi upload bắt đầu, gọi lại `files.getUploadURLExternal` để lấy URL mới theo cùng delivery/file metadata.
- Nếu upload bytes có thể đã thành công nhưng response bị mất, kiểm tra trạng thái upload và `file_id` trước khi gửi lại toàn bộ file.
- Nếu upload thành công nhưng `completeUploadExternal` thất bại, thử hoàn tất theo `file_id` nếu method cho phép; không lấy upload URL mới và upload lại ngay mà chưa đối soát.
- Nếu complete thành công nhưng database không lưu được, đối soát file theo `file_id`/metadata và cập nhật trạng thái local.

Với `response_url`, nếu response call thất bại vì URL hết hạn, dùng Web API với installation và message reference đã lưu nếu thao tác vẫn còn hợp lệ. Không thử lại URL hết hạn vô hạn.

Với signed link, không tự động gia hạn chỉ vì người nhận bấm link cũ. Tạo link mới cần kiểm tra quyền và audience tại thời điểm cấp; resource có thể đã thay đổi owner hoặc sensitivity kể từ khi Slack message được gửi.

## Kiểm thử bảo vệ capability URL

Kiểm thử nên xác minh không chỉ request thành công mà còn các đường rò rỉ và hành vi sau expiry.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Interaction payload có chữ ký hợp lệ và `response_url` hợp lệ | Backend gửi response đúng URL theo policy |
| Payload chữ ký sai nhưng có `response_url` | Không gọi URL và không lưu capability |
| `response_url` từ host không nằm trong allowlist | Từ chối outbound request |
| `response_url` chứa user-info hoặc scheme HTTP | Từ chối URL |
| HTTP client nhận redirect sang host ngoài allowlist | Không follow redirect |
| Exception từ HTTP client có query signature | Log đã redact, không lộ URL |
| Upload URL trả về từ Slack | Upload client dùng URL nguyên vẹn, không log hoặc thêm bot token |
| Upload URL hết hạn | Lấy URL mới theo quy trình và giữ trạng thái upload rõ ràng |
| Upload bytes thành công nhưng complete thất bại | Lưu trạng thái cần hoàn tất; không đánh dấu file đã chia sẻ |
| File ID đã có nhưng URL upload bị mất | Dùng `file_id` để tiếp tục/đối soát nếu API hỗ trợ |
| Signed URL chỉ có GET trên một object | PUT/DELETE và object khác bị từ chối |
| Signed URL hết hạn | Truy cập bị từ chối; canonical flow có thể cấp lại sau kiểm tra quyền |
| Signed URL bị forward cho người ngoài audience | Hệ thống không giả định Slack membership bảo vệ URL; áp dụng policy đã chọn |
| Message có link nhạy cảm | Unfurl được tắt khi phù hợp; URL vẫn không xuất hiện trong log |
| Trang đích tải analytics bên thứ ba | Referrer policy không làm lộ query signature |
| Người dùng yêu cầu TTL quá dài | Server áp dụng max TTL policy hoặc từ chối |
| Resource bị thu hồi quyền sau khi cấp link | Link bị revoke nếu hệ thống kiểm soát được; nếu không, TTL/policy được nêu rõ |

Unit test dùng fake clock để kiểm tra expiry và TTL. Test HTTP client với mock server để xác minh redirect, host validation, timeout và redaction. Không dùng response URL, upload URL hoặc signed URL production trong fixture hoặc test log.

## Checklist trước khi phát hành

- [ ] `response_url` chỉ được dùng từ interaction payload đã xác minh chữ ký.
- [ ] Không nhận URL capability do client cung cấp để backend POST/fetch tùy ý.
- [ ] Outbound URL được kiểm tra HTTPS, hostname allowlist, port và redirect.
- [ ] `response_url` được dùng trong thời hạn Slack quy định và không lưu lâu dài.
- [ ] Nếu cần phản hồi về sau, ưu tiên Web API với installation và `channel`/`ts` đã lưu.
- [ ] Upload URL chỉ dùng cho bytes của file tương ứng; không gắn bot token ngoài yêu cầu API.
- [ ] Lưu `file_id`, không dùng upload URL làm định danh tài nguyên.
- [ ] Upload và `completeUploadExternal` có trạng thái riêng; không đánh dấu `SHARED` quá sớm.
- [ ] Signed URL giới hạn đúng resource, method, audience và TTL.
- [ ] Link trong channel được coi là có thể bị forward; không dựa vào Slack membership để bảo vệ bearer URL.
- [ ] Ưu tiên canonical URL yêu cầu SSO/object-level authorization cho tài nguyên nhạy cảm hoặc cần truy cập lâu dài.
- [ ] Unfurl, logs, traces, proxy logs, error tracker và analytics được kiểm tra redaction.
- [ ] Trang signed URL áp dụng Referrer-Policy phù hợp và không tải tài nguyên bên thứ ba không cần thiết.
- [ ] Có cách thu hồi hoặc giới hạn hậu quả khi capability bị lộ.
- [ ] Retry sau expiry có đối soát side effect; không upload hoặc gửi lại mù quáng.
- [ ] Unit/integration test bao phủ host validation, TTL, redirect, logging và expiry.

## Kết luận

`response_url`, Slack upload URL và signed access URL đều có thể mang quyền truy cập hoặc thực hiện hành động, vì vậy cần được bảo vệ như credential. Chỉ dùng `response_url` từ interaction đã xác minh và trong thời hạn Slack quy định; dùng upload URL đúng một luồng upload rồi lưu `file_id`; với tài nguyên nguồn, ưu tiên canonical URL có SSO và kiểm tra quyền, chỉ cấp signed URL khi thực sự cần truy cập tạm thời. Giới hạn URL theo host, resource, method, audience và TTL; ngăn redirect tùy ý; redact query string khỏi log, trace và analytics; đồng thời xử lý expiry/retry bằng đối soát. Thiết kế này giảm nguy cơ lộ quyền truy cập qua Slack message, file upload, browser hoặc hệ thống quan sát của ứng dụng.
