# Quyền truy cập ảnh hoặc liên kết ngoài và nguy cơ lộ dữ liệu

## Ảnh và liên kết trong Slack có thể mở rộng phạm vi dữ liệu

Thông báo Slack thường chứa ảnh chụp màn hình, biểu đồ, tệp đính kèm hoặc liên kết tới ticket, dashboard và tài liệu nội bộ. Những thành phần này giúp người nhận xử lý nhanh hơn, nhưng cũng có thể làm lộ dữ liệu nếu quyền truy cập của tài nguyên không phù hợp với audience của channel.

Khi thiết kế hệ thống Java/Spring, cần xem xét riêng ba lớp:

1. **Quyền xem thông điệp Slack:** ai có thể đọc channel, thread hoặc tin nhắn nơi thông báo được đăng.
2. **Quyền xem tài nguyên gốc:** ai có thể mở ảnh, tệp hoặc trang web được tham chiếu từ thông điệp.
3. **Dữ liệu được gửi ra ngoài:** nội dung nào xuất hiện trong URL, preview, ảnh, metadata hoặc request tới dịch vụ bên ngoài.

Một người đọc được thông điệp không đương nhiên có quyền xem tài nguyên gốc. Ngược lại, một URL công khai có thể cho phép người ngoài channel xem nội dung dù họ không thể truy cập Slack workspace. Cần thiết kế quyền ở cả hai phía.

```mermaid
flowchart TD
    A[Ứng dụng Java/Spring tạo thông báo] --> B[Slack channel hoặc DM]
    B --> C[Người nhận đọc thông điệp]
    C --> D{Mở ảnh hoặc liên kết?}
    D --> E[Slack hoặc client tải ảnh/preview]
    D --> F[Trình duyệt mở hệ thống nguồn]
    E --> G[Kiểm tra khả năng truy cập tài nguyên]
    F --> H[Xác thực và phân quyền tại hệ thống nguồn]
    G --> I[Hiển thị hoặc từ chối]
    H --> I
```

Với module thông báo Slack cho Java/Spring, nguyên tắc cốt lõi là chỉ gửi nội dung mà audience được phép xem, và không biến URL thành một credential ngoài dự kiến.

## Phân biệt URL công khai, URL có xác thực và URL ký tạm thời

Không phải mọi URL đều có cùng mô hình quyền. Trước khi đưa URL vào `text`, Block Kit hoặc file metadata, hãy xác định loại tài nguyên và cách hệ thống nguồn kiểm soát truy cập.

| Loại URL | Cách truy cập | Rủi ro khi đưa vào Slack |
|---|---|---|
| URL công khai | Bất kỳ ai có URL đều có thể truy cập | Nội dung có thể được xem hoặc chia sẻ bên ngoài workspace |
| URL yêu cầu đăng nhập | Người dùng phải xác thực và được cấp quyền ở hệ thống nguồn | Thành viên channel có thể đọc link nhưng vẫn không có quyền mở tài nguyên |
| URL ký tạm thời (signed URL) | Người có URL có thể truy cập trong thời hạn và phạm vi được ký | URL hoạt động như bearer credential; người nhận hoặc log có thể sử dụng nó cho tới khi hết hạn hoặc bị thu hồi |
| URL qua cổng chia sẻ tổ chức | Nhà cung cấp kiểm tra danh tính, tenant hoặc quyền chia sẻ | Cần xác minh audience bên ngoài, guest và chính sách chia sẻ của nhà cung cấp |

### URL công khai

URL công khai phù hợp với tài liệu hoặc hình ảnh được phép công bố rộng rãi, ví dụ logo sản phẩm, ảnh hướng dẫn không nhạy cảm hoặc trang trạng thái công khai. Không dùng URL công khai cho ảnh chụp ticket, dashboard nội bộ, dữ liệu khách hàng hoặc màn hình chứa token.

Nếu một bucket lưu trữ hoặc CDN cho phép truy cập ẩn danh, bất kỳ ai có URL có thể xem tài nguyên. Việc chỉ gửi URL trong private channel không làm URL trở thành riêng tư. Người nhận có thể chuyển tiếp, sao chép hoặc đăng lại URL ở nơi khác.

### URL yêu cầu đăng nhập

Với trang ticket hoặc dashboard nội bộ, nên dùng URL ứng dụng yêu cầu đăng nhập và kiểm tra quyền trên từng đối tượng. Slack chỉ là nơi cung cấp đường dẫn. Khi người dùng mở link, hệ thống nguồn cần xác thực phiên và đánh giá quyền truy cập theo tài khoản hiện tại.

Không coi việc một người thuộc Slack channel là bằng chứng họ có quyền trong hệ thống ticket. Slack user ID và tài khoản nội bộ cần được ánh xạ rõ ràng nếu nghiệp vụ muốn cá nhân hóa đường dẫn hoặc kiểm soát thao tác.

### Signed URL là bearer credential

Signed URL thường chứa chữ ký, thời hạn hết hiệu lực và đôi khi cả tham số xác định quyền. Ai có URL đều có thể sử dụng URL trong giới hạn đã ký mà không cần đăng nhập thêm. Vì vậy, URL ký tạm thời phải được bảo vệ như secret trong suốt thời hạn hiệu lực.

Không đưa signed URL dài hạn vào channel đông người, public channel hoặc Slack Connect nếu tài nguyên không được phép chia sẻ cho toàn bộ audience. Hạn chế thời hạn và quyền của URL, nhưng nhớ rằng thời hạn ngắn không ngăn người nhận hợp lệ sao chép nội dung trong lúc URL còn hiệu lực.

Không ghi signed URL đầy đủ vào log ứng dụng, tracing, APM, analytics, ticket hỗ trợ hoặc CI/CD. Nếu cần chẩn đoán, chỉ ghi tên tài nguyên, ID tham chiếu không nhạy cảm, trạng thái HTTP và thời điểm hết hạn đã được làm sạch; loại bỏ query string chứa chữ ký.

## Quyền truy cập ảnh bên ngoài

Block Kit có thể hiển thị ảnh bằng image block hoặc image element trong một số loại block. Trường `image_url` phải trỏ tới một ảnh mà Slack có thể truy cập công khai. Một URL yêu cầu cookie đăng nhập, VPN nội bộ hoặc header Authorization riêng thường không đáp ứng yêu cầu hiển thị này.

Ví dụ image block:

```json
{
  "type": "image",
  "image_url": "https://cdn.example.com/public/status-chart.png",
  "alt_text": "Biểu đồ trạng thái dịch vụ trong 24 giờ"
}
```

Ví dụ trên chỉ phù hợp nếu ảnh thực sự được phép truy cập công khai. `alt_text` mô tả nội dung cho khả năng truy cập; nó không kiểm soát quyền truy cập ảnh.

### Không đặt ảnh nội bộ lên URL công khai chỉ để Slack hiển thị

Một cách triển khai sai thường gặp là đưa ảnh chụp màn hình từ hệ thống nội bộ lên bucket công khai để `image_url` tải được. Cách này có thể làm lộ dữ liệu khách hàng, email, mã ticket, thông tin tài khoản hoặc chi tiết vận hành. Cũng không nên tắt xác thực của một endpoint ảnh nội bộ chỉ để Slack render được.

Trước khi sử dụng URL ảnh, hãy kiểm tra:

- Ảnh có chứa dữ liệu cá nhân, bí mật kinh doanh, thông tin xác thực hoặc dữ liệu vận hành nhạy cảm không?
- URL có cho phép truy cập ẩn danh hay không?
- Tài nguyên có được lưu trong CDN/bucket công khai hoặc có thể bị index không?
- Dịch vụ lưu trữ có ghi URL, IP, user agent hoặc thông tin request vào access log không?
- Audience của Slack channel có đúng với audience được phép xem ảnh không?
- Ảnh có bị giữ lại theo retention của CDN, Slack hoặc hệ thống lưu trữ sau khi thông điệp bị xóa không?

Nếu ảnh không được phép công khai, hãy chọn cách chia sẻ có xác thực, ví dụ tải tệp lên Slack và chia sẻ vào conversation được phép, hoặc gửi một liên kết tới hệ thống nội bộ yêu cầu đăng nhập. Việc chọn cách nào phụ thuộc loại dữ liệu, chính sách workspace và chính sách lưu giữ của tổ chức.

## Chia sẻ tệp bằng Slack và quyền của conversation

Nếu muốn chia sẻ ảnh hoặc tệp riêng tư trong Slack, cân nhắc dùng Slack file upload flow thay vì công khai hóa URL nguồn. Với Web API hiện đại, quy trình tải tệp lên thường gồm:

1. Gọi `files.getUploadURLExternal` để nhận URL tải lên tạm thời và file ID.
2. Gửi bytes của tệp tới URL tải lên do Slack trả về.
3. Gọi `files.completeUploadExternal` để hoàn tất và chia sẻ tệp vào channel hoặc conversation phù hợp.

Các bước cụ thể và schema cần theo tài liệu Slack API cùng phiên bản SDK đang dùng. App thường cần scope `files:write`; bot cũng cần có quyền truy cập conversation đích. Chỉ hoàn tất upload mà không chia sẻ vào conversation có thể không tạo ra trải nghiệm người nhận mong muốn.

Ví dụ cấu trúc khái niệm của yêu cầu hoàn tất chia sẻ:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "Biểu đồ trạng thái đã làm sạch"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Biểu đồ tổng hợp không chứa dữ liệu khách hàng."
}
```

Đây là payload minh họa, không phải ví dụ đầy đủ cho mọi phiên bản API. Khi chia sẻ file, Slack áp dụng quyền truy cập theo conversation và chính sách workspace. Thành viên có thể xem tệp theo quyền Slack; việc xóa message chứa link file không nhất thiết tương đương xóa file gốc hoặc mọi bản sao đã tải xuống.

### Kiểm soát tệp trước khi upload

Trước khi gửi tệp lên Slack, ứng dụng nên:

- Xác minh loại MIME và phần mở rộng thực tế; không tin tên file do người dùng cung cấp.
- Giới hạn kích thước, số lượng và loại tệp được phép.
- Quét malware hoặc áp dụng kiểm tra nội dung theo quy trình bảo mật của tổ chức.
- Loại bỏ metadata không cần thiết, ví dụ EXIF GPS trong ảnh nếu không phục vụ nghiệp vụ.
- Làm mờ hoặc cắt bỏ thông tin nhạy cảm trong ảnh chụp màn hình.
- Đặt tên tệp không chứa email, tên khách hàng, mã định danh cá nhân hoặc dữ liệu bí mật.
- Chọn đúng channel/DM và xác nhận audience được phép xem file.

Không gửi tệp lớn hoặc nhiều ảnh lặp lại vào channel cảnh báo nếu một liên kết nội bộ đã đáp ứng nhu cầu. Tệp đã upload có thể chịu chính sách retention, export và eDiscovery của workspace; cần tính đến vòng đời dữ liệu đó.

## Link preview và unfurl có thể tiết lộ thêm nội dung

Khi một thông điệp chứa URL, Slack có thể tạo preview (unfurl) cho liên kết. Preview giúp người nhận thấy tiêu đề, mô tả hoặc hình ảnh đại diện mà không cần mở trang. Tuy nhiên, nội dung preview có thể làm lộ thêm dữ liệu từ trang nguồn vào channel.

Một số rủi ro cần xem xét:

- Tiêu đề trang chứa tên khách hàng, mã ticket hoặc nội dung nội bộ.
- Open Graph metadata có mô tả hoặc ảnh đại diện nhạy cảm.
- URL có query string chứa token, email, mã phiên hoặc thông tin định danh.
- Hệ thống nguồn ghi nhận request preview trong access log hoặc analytics.
- Link trỏ tới tài liệu chia sẻ rộng hơn audience của channel.

Với `chat.postMessage`, có thể điều khiển preview bằng các trường `unfurl_links` và `unfurl_media`. Ví dụ, tắt preview khi gửi một link nhạy cảm:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Mở ticket trong hệ thống nội bộ: " + ticketUrl)
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

Tắt unfurl giúp tránh hiển thị preview tự động, nhưng **không làm URL trở nên riêng tư**. Thành viên vẫn có thể sao chép link và mở nó; nếu URL là public hoặc signed URL, quyền truy cập vẫn theo chính URL đó. Đừng dựa vào cài đặt preview như một biện pháp phân quyền.

Nếu cần hiển thị preview tùy chỉnh, chỉ cung cấp metadata đã được phân loại và phê duyệt. Không đưa toàn bộ nội dung trang, dữ liệu khách hàng hoặc thông tin nhạy cảm vào phần mô tả preview.

## Rủi ro từ query string, redirect và access log

URL có thể xuất hiện ở nhiều nơi ngoài phần nội dung Slack:

- Lịch sử trình duyệt, clipboard và ảnh chụp màn hình.
- Access log của reverse proxy, CDN, web server hoặc hệ thống nguồn.
- APM, distributed tracing, analytics và hệ thống chống lỗi.
- Link unfurl, công cụ quét bảo mật hoặc hệ thống preview của bên thứ ba.
- Bản sao trong ticket, email, tài liệu hoặc cuộc trò chuyện khác.

Không đưa token truy cập, session ID, API key, mật khẩu, signed query parameter hoặc dữ liệu cá nhân vào URL được gửi trong Slack. Nếu ứng dụng cần định tuyến tới đối tượng, hãy dùng ID tham chiếu không nhạy cảm và xác thực người dùng tại trang đích.

Tránh open redirect. Không nhận một URL đầy đủ từ dữ liệu nghiệp vụ hoặc người dùng rồi đưa thẳng vào button/link. Hãy tạo URL từ base URL đáng tin cậy được cấu hình trong môi trường và đường dẫn được kiểm tra. Nếu phải cho phép nhiều hostname, dùng allowlist chính xác thay vì kiểm tra chuỗi con đơn giản.

Ví dụ helper tạo URL từ base URL cấu hình và ticket ID có định dạng giới hạn:

```java
public URI ticketUri(String ticketId, URI configuredBaseUrl) {
    if (ticketId == null || !ticketId.matches("[A-Z0-9-]{1,32}")) {
        throw new IllegalArgumentException("Invalid ticket ID");
    }
    if (!"https".equalsIgnoreCase(configuredBaseUrl.getScheme())
            || !"support.example.com".equalsIgnoreCase(configuredBaseUrl.getHost())) {
        throw new IllegalStateException("Untrusted support base URL");
    }
    return configuredBaseUrl.resolve("/tickets/" + ticketId);
}
```

Đây là ví dụ giới hạn cho một hostname cố định. Với hệ thống nhiều tenant hoặc nhiều môi trường, hãy kiểm tra hostname theo cấu hình đã được phê duyệt và tránh để dữ liệu request tự quyết định host đích.

## Quyền của Slack channel không thay thế quyền của hệ thống nguồn

Một thông điệp có thể được đăng vào public channel, private channel, DM hoặc Slack Connect. Trước khi chia sẻ ảnh/link, cần kiểm tra membership, guest, thành viên ngoài tổ chức và chính sách của workspace. Public channel có thể có audience rộng hơn nhóm trực tiếp xử lý ticket; Slack Connect có thể đưa nội dung tới thành viên thuộc tổ chức khác.

Ngay cả trong private channel, người nhận có thể tải ảnh, sao chép link hoặc chụp màn hình. Nếu link trỏ tới ứng dụng nội bộ, hệ thống nguồn vẫn phải kiểm tra quyền cho từng người dùng. Nếu file được chia sẻ bằng Slack, quyền truy cập file cần được đánh giá theo conversation và cài đặt chia sẻ của workspace.

Một số tình huống cần tránh:

- Đăng ảnh chụp dashboard nội bộ vào public channel vì bot có thể gửi tới channel đó.
- Gửi signed URL cho ảnh khách hàng vào channel có Slack Connect guest.
- Dùng link “anyone with the link” cho tài liệu chỉ dành cho nhân viên.
- Đưa link đến hồ sơ cá nhân vào DM nhóm mà không kiểm tra người tham gia.
- Cho rằng xóa thông điệp sẽ thu hồi mọi bản sao đã được tải hoặc chia sẻ trước đó.

Định tuyến cảnh báo và lựa chọn nội dung phải dựa trên phân loại dữ liệu. Nếu không xác định được audience của channel hoặc quyền của tài nguyên, chỉ gửi một thông báo tối thiểu có mã tham chiếu và hướng dẫn người nhận truy cập hệ thống nguồn theo quyền của họ.

## Thiết kế chính sách chia sẻ trong Java/Spring

Thay vì để mỗi service tự quyết định URL nào được đưa vào Slack, hãy tập trung quy tắc trong một lớp chia sẻ tài nguyên. Lớp này có thể phân loại tài nguyên, kiểm tra audience, chọn phương thức chia sẻ và quyết định có bật unfurl hay không.

Ví dụ mô hình đơn giản:

```java
public enum ResourceVisibility {
    PUBLIC,
    AUTHENTICATED,
    CONFIDENTIAL
}

public record SlackResource(
    String referenceId,
    URI url,
    ResourceVisibility visibility,
    boolean containsPersonalData
) {}

public record SlackShareDecision(
    boolean allowed,
    boolean unfurlLinks,
    String reason
) {}
```

Chính sách có thể áp dụng như sau:

- `PUBLIC`: chỉ chia sẻ khi hostname thuộc danh sách được duyệt và nội dung đã được phép công khai.
- `AUTHENTICATED`: chia sẻ link tới ứng dụng nguồn yêu cầu đăng nhập; không gắn credential vào URL; cân nhắc tắt unfurl.
- `CONFIDENTIAL`: không tạo URL công khai hoặc signed URL trong message; dùng kênh chia sẻ được kiểm soát, chẳng hạn file upload vào conversation đã được duyệt hoặc chỉ gửi mã tham chiếu tới hệ thống nguồn.
- `containsPersonalData`: yêu cầu kiểm tra audience và phân loại dữ liệu trước khi gửi; không đưa dữ liệu cá nhân vào title, preview hoặc filename nếu không cần.

Đây là mô hình minh họa; chính sách thực tế cần phản ánh phân loại dữ liệu và yêu cầu tuân thủ của tổ chức. Không nên để boolean `allowed` là quyết định duy nhất nếu ứng dụng cần ghi lại lý do, người phê duyệt hoặc điều kiện hết hạn.

### Ví dụ tạo thông báo chỉ chứa liên kết nội bộ

```java
public String formatTicketAlert(SupportTicket ticket) {
    String ticketId = validateTicketId(ticket.id());
    URI link = ticketUrlFactory.forTicket(ticketId);

    return "*Ticket " + ticketId + " cần được xử lý*\n"
        + "Mức độ: " + ticket.severity() + "\n"
        + "Mở trong hệ thống hỗ trợ: " + link;
}
```

Trong ví dụ, URL được tạo từ factory có base URL đã cấu hình. Trang ticket phải yêu cầu đăng nhập và kiểm tra quyền đối tượng. Nếu ticket chứa dữ liệu cá nhân, không chèn tiêu đề hoặc nội dung trao đổi của khách hàng vào thông điệp Slack nếu audience chưa được xác minh.

## Xử lý khi phát hiện link hoặc ảnh đã bị lộ

Nếu phát hiện URL công khai hoặc signed URL chứa dữ liệu không được phép chia sẻ, hãy coi đây là sự cố dữ liệu/credential theo quy trình tổ chức:

1. Xác định tài nguyên, channel, audience, thời điểm gửi và loại URL đã bị chia sẻ.
2. Với signed URL, thu hồi hoặc vô hiệu hóa quyền truy cập nếu nhà cung cấp hỗ trợ; nếu không, giảm thời hạn hoặc xoay khóa/chính sách ký theo quy trình.
3. Với URL công khai, gỡ quyền public, thu hồi link chia sẻ hoặc chuyển tài nguyên về vùng lưu trữ có xác thực.
4. Xóa hoặc cập nhật thông điệp Slack nếu phù hợp, nhưng không giả định việc này xóa được bản sao người nhận đã tải xuống hoặc lưu lại.
5. Rà soát log, tracing, CDN, analytics, ticket và các nơi URL có thể đã được sao chép; redact hoặc xử lý theo quy trình phản ứng sự cố.
6. Đánh giá dữ liệu đã lộ, người có thể truy cập và nghĩa vụ thông báo nội bộ/pháp lý.
7. Sửa quy tắc formatter, audience hoặc chia sẻ tài nguyên để tránh lặp lại.

Không đăng lại URL bị lộ trong báo cáo sự cố. Dùng ID tham chiếu và giá trị đã che khi trao đổi với nhóm xử lý.

## Ma trận lựa chọn cách chia sẻ

| Loại nội dung | Cách chia sẻ nên cân nhắc | Điều kiện chính |
|---|---|---|
| Logo hoặc ảnh công khai | Block Kit image với HTTPS URL công khai | Xác nhận ảnh không chứa dữ liệu nhạy cảm và được phép công bố |
| Dashboard nội bộ | Link tới ứng dụng yêu cầu đăng nhập | Kiểm tra quyền từng người dùng và cân nhắc tắt unfurl |
| Ảnh chụp ticket có dữ liệu cá nhân | Không dùng URL công khai; làm mờ dữ liệu hoặc chia sẻ qua cơ chế được phê duyệt | Audience channel phải được phép xem; giới hạn nội dung trước khi upload |
| Tài liệu nội bộ trong kho có kiểm soát | Link của nhà cung cấp với xác thực tổ chức | Kiểm tra guest, Slack Connect và quyền chia sẻ của kho tài liệu |
| Tệp cần xem trực tiếp trong Slack | Slack file upload và chia sẻ vào conversation phù hợp | Scope, quyền app, kiểm tra tệp và retention của workspace |
| Tài nguyên rất nhạy cảm | Chỉ gửi mã tham chiếu và yêu cầu truy cập hệ thống nguồn | Không gửi nội dung hoặc bearer URL vào Slack |

## Checklist trước khi gửi ảnh hoặc link

- [ ] Đã phân loại dữ liệu trong ảnh, tệp, trang đích và metadata preview.
- [ ] Đã xác định audience thực tế của channel, DM hoặc Slack Connect.
- [ ] URL công khai chỉ dùng cho tài nguyên được phép công bố rộng rãi.
- [ ] URL yêu cầu đăng nhập được bảo vệ bằng xác thực và phân quyền tại hệ thống nguồn.
- [ ] Signed URL được coi như secret; không đưa vào channel rộng hoặc log.
- [ ] Image URL công khai không chứa ảnh chụp màn hình nội bộ hoặc dữ liệu cá nhân.
- [ ] Tệp được kiểm tra MIME, kích thước, malware và metadata trước khi upload.
- [ ] Unfurl được tắt khi preview có thể làm lộ dữ liệu; hiểu rằng tắt unfurl không bảo vệ chính URL.
- [ ] Link được tạo từ base URL đáng tin cậy; không có open redirect hoặc query string chứa credential.
- [ ] Có quy trình thu hồi link, xử lý lộ dữ liệu và rà soát bản sao khi xảy ra sự cố.

## Kết luận

Ảnh và liên kết ngoài có thể làm dữ liệu vượt khỏi phạm vi người đọc thông điệp Slack. Quyền truy cập channel, quyền của tài nguyên gốc và dữ liệu trong URL/preview phải được đánh giá riêng. Chỉ dùng `image_url` công khai cho ảnh thực sự được phép công bố; với ảnh riêng tư, cân nhắc chia sẻ tệp qua Slack hoặc link tới hệ thống nguồn có xác thực. Xem signed URL như bearer credential, kiểm soát unfurl, tránh credential trong query string và kiểm tra audience trước khi gửi. Nếu xảy ra rò rỉ, thu hồi quyền truy cập, xử lý bản sao và cập nhật chính sách chia sẻ trong ứng dụng Java/Spring.
