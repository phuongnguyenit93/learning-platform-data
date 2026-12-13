# Chọn liên kết báo cáo, image block hoặc file được lưu trong Slack

Một thông báo Slack có thể dẫn người nhận tới báo cáo trong hệ thống, hiển thị một hình ảnh ngay trong message hoặc chia sẻ một file để người dùng mở và tải xuống trong Slack. Ba cách này phục vụ các mục đích khác nhau. Chọn đúng cách giúp người nhận xem được thông tin cần thiết, giữ quyền truy cập phù hợp và tránh đưa dữ liệu nhạy cảm vào một URL công khai.

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring gửi thông báo bằng Incoming Webhooks hoặc Slack Web API, có thể trình bày bằng Block Kit và định tuyến tới channel hoặc thread. Incoming Webhook phù hợp để gửi message một chiều, còn việc tải file lên Slack cần dùng Web API. Bài này hướng dẫn chọn liên kết báo cáo, image block hoặc file được lưu trong Slack, đồng thời giải thích cách chuẩn bị URL, chia sẻ file, kiểm soát quyền và kiểm thử.

## 1. Chọn hình thức chia sẻ theo mục tiêu

Trước khi tạo payload, hãy xác định người nhận cần làm gì với nội dung:

| Nhu cầu | Hình thức phù hợp | Lợi ích chính |
|---|---|---|
| Mở dashboard, báo cáo hoặc trang chi tiết trong hệ thống | Liên kết tới báo cáo | Dữ liệu tiếp tục được quản lý trong ứng dụng nguồn và áp dụng quyền truy cập hiện có |
| Xem nhanh biểu đồ, ảnh minh họa hoặc sơ đồ trong message | Block Kit image block | Người nhận nhìn thấy hình ảnh ngay trong Slack |
| Chia sẻ PDF, CSV, log bundle, ảnh gốc hoặc tài liệu cần tải xuống | File được upload và chia sẻ trong Slack | File có metadata và quyền truy cập theo Slack workspace/channel |
| Chia sẻ nội dung lớn hoặc cần kiểm soát phiên bản ở hệ thống nguồn | Liên kết tới báo cáo hoặc kho tài liệu | Tránh tạo nhiều bản sao file |
| Chia sẻ file chỉ cho nhóm có quyền trong một channel | Upload file và chia sẻ tới channel được phép | Slack kiểm soát khả năng xem file theo quyền của workspace và channel |

Có thể kết hợp các hình thức. Ví dụ, message cảnh báo có một ảnh biểu đồ nhỏ để xem nhanh, một liên kết tới dashboard chi tiết và một file CSV đính kèm để phân tích. Tuy nhiên, mỗi phần phải có lý do rõ ràng; không gửi cả ảnh, file và nhiều URL nếu người nhận chỉ cần một đường dẫn.

Một quyết định nhanh:

- Nếu báo cáo đã có trong ứng dụng nội bộ và người nhận cần dữ liệu mới nhất, gửi link tới báo cáo.
- Nếu hình ảnh là nội dung chính cần xem ngay trong channel, dùng image block.
- Nếu người nhận cần giữ, tải xuống hoặc chuyển tiếp một tài liệu, upload file vào Slack.
- Nếu dữ liệu chỉ dành cho một nhóm, bảo đảm quyền truy cập ở cả hệ thống nguồn lẫn Slack; đừng biến URL riêng tư thành URL công khai để tiện hiển thị.

## 2. Gửi liên kết tới báo cáo

Liên kết là lựa chọn tốt khi nội dung đã tồn tại trong một ứng dụng như dashboard giám sát, hệ thống ticket, trang triển khai hoặc cổng báo cáo. Slack message chỉ cần cung cấp ngữ cảnh ngắn, mã sự kiện và URL mà người nhận được phép mở.

Ví dụ dùng mrkdwn link:

~~~java
String text = "*Báo cáo triển khai đã sẵn sàng*\n"
        + "Dịch vụ: billing-api\n"
        + "Môi trường: production\n"
        + "<https://reports.example.invalid/deployments/dep-4821|Mở báo cáo triển khai>";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));

if (!response.isOk()) {
    throw new SlackMessageException(response.getError());
}
~~~

Tên miền example.invalid chỉ là ví dụ. Trong production, backend nên tạo URL từ route đã được cấu hình hoặc từ ID tài nguyên đã xác thực, không ghép hostname tùy ý từ request bên ngoài.

Một liên kết tốt nên:

- Dùng HTTPS.
- Trỏ tới một tài nguyên cụ thể, không phải trang chủ chung chung.
- Có quyền truy cập phù hợp với người nhận.
- Có thời hạn nếu đó là signed URL tạm thời.
- Không chứa access token, API key, session cookie hoặc dữ liệu bí mật trong query string.
- Có nhãn dễ hiểu, ví dụ “Mở báo cáo”, thay vì hiển thị một URL dài.

### Liên kết nội bộ và quyền truy cập

Nếu báo cáo nằm sau đăng nhập, người nhận phải có tài khoản và quyền tương ứng trong hệ thống nguồn. Việc message được gửi tới một Slack channel không tự cấp quyền xem báo cáo. Backend không nên phát hành một URL ký số có thời hạn dài hoặc phạm vi quá rộng chỉ để mọi thành viên Slack mở được.

Nếu dùng signed URL, hãy giới hạn tài nguyên, thời hạn và quyền truy cập. Tránh ghi toàn bộ signed URL vào log, audit record hoặc hệ thống theo dõi có nhiều người đọc. Khi URL hết hạn, người nhận có thể mở lại báo cáo từ ứng dụng để lấy liên kết mới.

### Kiểm soát preview và unfurl

Slack có thể tạo preview khi message chứa URL. Preview hữu ích cho liên kết công khai hoặc dữ liệu đã được phép hiển thị. Với báo cáo nội bộ hoặc URL chứa thông tin nhạy cảm, hãy cân nhắc tắt unfurl để tránh hiển thị nội dung ngoài dự kiến.

Ví dụ:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text("Báo cáo kiểm tra quyền truy cập: <https://portal.example.invalid/reports/access-4821|Mở báo cáo>")
        .unfurlLinks(false)
        .unfurlMedia(false));
~~~

Tên builder method có thể khác theo phiên bản Slack Java SDK mà dự án sử dụng. Ý nghĩa của hai tùy chọn là kiểm soát preview cho link và media; hãy xác nhận kiểu request trong dependency đang dùng.

Không dựa vào việc preview không xuất hiện để bảo vệ dữ liệu. Quyền truy cập phải được áp dụng tại hệ thống lưu báo cáo, còn việc tắt unfurl chỉ kiểm soát cách Slack trình bày message.

## 3. Hiển thị hình ảnh bằng Block Kit image block

Image block phù hợp khi hình ảnh giúp người nhận hiểu trạng thái nhanh mà không phải mở một trang khác. Ví dụ:

- Biểu đồ xu hướng lỗi hoặc độ trễ.
- Ảnh chụp màn hình giao diện có thể chia sẻ.
- Sơ đồ kiến trúc hoặc luồng xử lý.
- Hình minh họa trạng thái triển khai.

Một image block cơ bản có trường image_url và alt_text:

~~~json
{
  "text": "Biểu đồ độ trễ API trong 30 phút gần nhất.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Độ trễ API tăng trên billing-api*"
      }
    },
    {
      "type": "image",
      "image_url": "https://cdn.example.invalid/charts/billing-latency.png",
      "alt_text": "Biểu đồ độ trễ API của billing-api trong 30 phút gần nhất"
    }
  ]
}
~~~

image_url phải là URL mà Slack có thể truy cập để tải ảnh. Một địa chỉ localhost, URL chỉ truy cập được trong mạng riêng hoặc URL cần cookie đăng nhập của trình duyệt người dùng thường không phù hợp. Nếu ảnh cần bảo mật, cân nhắc dùng file được upload và chia sẻ trong Slack hoặc một dịch vụ ảnh có cơ chế truy cập phù hợp với Slack.

alt_text mô tả nội dung ảnh cho người dùng dùng công nghệ hỗ trợ và cho trường hợp ảnh không hiển thị. Không để alt_text rỗng hoặc chỉ ghi “image”; hãy mô tả ý nghĩa, ví dụ “Tỷ lệ lỗi tăng từ 0,2% lên 4,8% trong 10 phút”.

### Tạo image block bằng Java

Có thể dựng payload dưới dạng DTO hoặc Map rồi để Jackson serialize:

~~~java
Map<String, Object> imageBlock = Map.of(
        "type", "image",
        "image_url", chartUrl,
        "alt_text", "Biểu đồ độ trễ API của billing-api trong 30 phút gần nhất"
);

Map<String, Object> payload = Map.of(
        "text", "Biểu đồ độ trễ API của billing-api.",
        "blocks", List.of(imageBlock)
);
~~~

Khi dùng Slack Java SDK, có thể tạo Block Kit bằng các model builder của SDK hoặc dùng JSON object phù hợp với API client của dự án. Tên lớp và builder phụ thuộc phiên bản dependency. Dù chọn cách nào, cần kiểm tra payload theo schema Block Kit trước khi gửi.

### URL ảnh và bảo mật

Không đặt URL ảnh private có token truy cập hoặc chữ ký không giới hạn vào message. Nếu phải dùng URL tạm thời, giới hạn thời gian và quyền tải, đồng thời tránh log URL. Cần lưu ý Slack có thể tải ảnh ở thời điểm khác với lúc message được gửi; URL hết hạn quá sớm có thể làm ảnh không hiển thị cho người nhận mở message sau đó.

Không dùng URL từ dữ liệu đầu vào không tin cậy làm image_url. Backend nên chọn ảnh từ storage hoặc dịch vụ đã được cấu hình, kiểm tra scheme HTTPS, hostname được phép, loại nội dung và kích thước trước khi đưa vào payload. Điều này giúp giảm nguy cơ server-side request forgery và tải nội dung không mong muốn.

Nếu hình ảnh chỉ là một phần của báo cáo lớn, gửi link báo cáo và có thể thêm ảnh preview. Nếu hình ảnh chứa dữ liệu cá nhân hoặc bí mật vận hành, chỉ chia sẻ trong channel được phê duyệt và xác nhận cách Slack truy xuất ảnh không làm lộ nội dung ra bên ngoài.

## 4. Upload và chia sẻ file được lưu trong Slack

Khi người nhận cần tải file, lưu một bản trong Slack hoặc xem tài liệu trong giao diện Slack, hãy dùng Slack Web API để upload file. Incoming Webhook chỉ gửi message; nó không thay thế API upload file.

Luồng upload file hiện đại của Slack sử dụng quy trình upload ngoài gồm ba bước:

1. Gọi files.getUploadURLExternal để lấy URL upload tạm thời và file ID.
2. Gửi nội dung nhị phân của file tới URL được cấp.
3. Gọi files.completeUploadExternal để hoàn tất upload và có thể chia sẻ file tới channel.

File chưa được hoàn tất ở bước cuối có thể chưa xuất hiện như file đã chia sẻ trong Slack. Không dừng sau khi nhận upload URL hoặc sau khi truyền bytes; phải hoàn tất quy trình.

### Bước 1: lấy upload URL và file ID

Backend gọi Web API files.getUploadURLExternal bằng bot token được cấp quyền phù hợp. Request cần tên file và kích thước nội dung tính bằng byte.

Ví dụ payload khái niệm:

~~~json
{
  "filename": "incident-INC-4821-summary.pdf",
  "length": 48210
}
~~~

Slack trả về một upload URL tạm thời và file ID. Giữ hai giá trị này trong bộ nhớ của tác vụ upload; không ghi upload URL ra log vì nó là URL tạm thời có khả năng cho phép tải dữ liệu lên.

### Bước 2: truyền bytes tới upload URL

Gửi nội dung file bằng HTTP POST tới upload URL do Slack trả về. Body là bytes của file, không phải JSON chứa đường dẫn file. Dùng Content-Type phù hợp với loại nội dung, hoặc application/octet-stream nếu client không có loại cụ thể.

Ví dụ với WebClient:

~~~java
webClient.post()
        .uri(uploadUrl)
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .contentLength(fileBytes.length)
        .bodyValue(fileBytes)
        .retrieve()
        .toBodilessEntity()
        .block();
~~~

Đây là ví dụ đồng bộ đơn giản. Trong ứng dụng reactive, compose Mono thay vì gọi block. Với file lớn, nên stream nội dung thay vì đọc toàn bộ vào byte array. Kiểm tra response của upload URL trước khi tiếp tục; nếu truyền bytes thất bại, không gọi bước complete như thể upload đã thành công.

Upload URL là đích do Slack cấp, không phải URL người dùng tự nhập. Không cho client bên ngoài chỉ định upload URL hoặc hostname tùy ý.

### Bước 3: hoàn tất upload và chia sẻ file

Sau khi upload bytes thành công, gọi files.completeUploadExternal với file ID. Nếu muốn chia sẻ file vào channel, truyền channel ID đã được xác thực và nội dung bình luận ban đầu nếu cần.

Ví dụ payload khái niệm:

~~~json
{
  "files": [
    {
      "id": "F1234567890",
      "title": "Tóm tắt sự cố INC-4821"
    }
  ],
  "channel_id": "C1234567890",
  "initial_comment": "Bản tóm tắt sự cố đã sẵn sàng."
}
~~~

Slack trả về thông tin file khi hoàn tất. Lưu file ID và permalink được Slack cung cấp nếu ứng dụng cần tham chiếu file sau này. Không tự tạo permalink từ file ID hoặc suy đoán URL theo mẫu.

Một số lựa chọn chia sẻ hoặc trường request có thể phụ thuộc API và phiên bản SDK. Hãy kiểm tra schema hiện hành của files.completeUploadExternal trước khi dùng các tham số bổ sung. Với file riêng tư, chỉ chia sẻ vào channel đã được phê duyệt; không tạo public link trừ khi nghiệp vụ và chính sách bảo mật cho phép rõ ràng.

### Ví dụ tổ chức service Java

Có thể tách quy trình upload thành service riêng để quản lý ba bước và tránh trộn logic file với logic gửi message:

~~~java
public interface SlackFileUploader {
    SlackFileReference uploadAndShare(
            String workspaceId,
            String channelId,
            String filename,
            byte[] content,
            String title,
            String initialComment);
}
~~~

SlackFileReference là kiểu dữ liệu nội bộ có thể chứa file ID, title và permalink do Slack trả về. Phần triển khai cần:

- Chọn bot token theo workspace installation.
- Kiểm tra files:write và quyền truy cập channel.
- Gọi files.getUploadURLExternal với filename và content length.
- POST bytes tới upload URL.
- Kiểm tra kết quả truyền bytes.
- Gọi files.completeUploadExternal để hoàn tất và chia sẻ.
- Lưu file ID/permalink và trạng thái upload.
- Xử lý lỗi theo từng giai đoạn, không log credential hoặc upload URL.

Không gọi phương thức upload cũ nếu nó đã bị Slack ngừng hỗ trợ trong môi trường triển khai. Dùng external upload flow hiện hành và kiểm tra Slack Java SDK có phương thức tương ứng ở phiên bản dự án đang dùng hay không.

## 5. Quyền OAuth cần thiết cho file

Upload và chia sẻ file cần scope phù hợp trên bot token. Scope thường dùng cho thao tác ghi file là files:write. Nếu backend cần đọc metadata hoặc nội dung file qua API, có thể cần thêm scope đọc phù hợp như files:read, tùy phương thức cụ thể.

Ngoài scope, bot cần có quyền truy cập channel đích. Một token có files:write không đồng nghĩa bot được phép chia sẻ vào mọi private channel trong workspace. Mời bot vào channel đã được phê duyệt và lưu channel ID trong cấu hình định tuyến.

| Thao tác | Điều cần kiểm tra |
|---|---|
| Upload file | Bot token và scope files:write |
| Chia sẻ file tới channel | Scope ghi file, channel ID hợp lệ và quyền truy cập channel |
| Đọc metadata file | Scope đọc phù hợp với API được gọi |
| Gửi message kèm link file | Quyền gửi message phù hợp, thường là chat:write |
| Hiển thị ảnh qua URL ngoài | Slack có thể truy cập URL và nội dung được phép chia sẻ |

Nếu vừa upload file vừa gửi một message riêng có link hoặc Block Kit, có thể cần cả quyền file và quyền gửi message. Không xin thêm scope đọc file nếu ứng dụng chỉ upload và chia sẻ file mà không cần đọc metadata sau đó.

Khi bổ sung scope, cập nhật cấu hình Slack app và yêu cầu workspace cài đặt lại/ủy quyền lại để quyền mới được cấp. Kiểm tra scope thực tế trên installation trước khi bật chức năng.

## 6. Chọn link file, permalink hay URL riêng tư

Slack có thể trả về nhiều URL trong metadata file. Cần phân biệt:

- permalink: liên kết tới trang file trong Slack. Người mở cần được xác thực và có quyền truy cập file/channel tương ứng.
- url_private: URL tải nội dung riêng tư qua cơ chế xác thực Slack, thường cần gửi bearer token hợp lệ khi gọi từ backend.
- permalink_public: liên kết công khai chỉ có khi file được chia sẻ công khai theo cơ chế Slack; không bật nếu không có lý do và phê duyệt.

Ưu tiên permalink khi muốn người nhận mở file trong Slack. Không đưa url_private vào image_url hoặc link công khai rồi kỳ vọng Slack/người dùng tự có quyền tải. Khi backend cần tải nội dung riêng tư, gọi API phù hợp bằng token được bảo vệ và kiểm tra quyền truy cập.

Không bật chia sẻ công khai chỉ để khắc phục trường hợp người nhận không mở được file. Hãy kiểm tra người nhận có ở đúng workspace/channel và app đã chia sẻ file đúng nơi chưa. Nếu tài liệu phải được truy cập từ bên ngoài workspace, dùng hệ thống lưu trữ và chia sẻ tài liệu có chính sách truy cập được phê duyệt.

## 7. Chia sẻ file trong channel hoặc theo ngữ cảnh thread

Khi hoàn tất upload và chia sẻ file với channel ID, Slack sẽ tạo nội dung chia sẻ trong channel đó theo hành vi của API. Nếu ứng dụng cần gắn file với một cuộc trao đổi cụ thể, hãy lưu channel ID, file ID và message/thread metadata nếu response cung cấp.

Với quy trình thread, một cách dễ kiểm soát là:

1. Gửi message gốc về sự cố và lưu channel cùng ts.
2. Upload file và chia sẻ vào channel đã được xác thực.
3. Gửi reply trong thread gốc bằng chat.postMessage với thread_ts của message cha, kèm permalink của file vừa upload.
4. Lưu liên kết giữa incident, file ID và message/thread.

Ví dụ reply tham chiếu file:

~~~java
ChatPostMessageResponse reply = methods.chatPostMessage(request -> request
        .channel(channelId)
        .threadTs(parentMessageTs)
        .text("File phân tích đính kèm: <" + filePermalink + "|Mở file trong Slack>"));

if (!reply.isOk()) {
    throw new SlackMessageException(reply.getError());
}
~~~

Cách này tạo một reply rõ ràng trong thread với liên kết tới file đã chia sẻ. Nếu API hoặc SDK đang dùng hỗ trợ gắn file trực tiếp vào thread trong quy trình complete upload, hãy kiểm tra tài liệu và schema tương ứng trước khi sử dụng. Không tự thêm thread_ts vào request nếu phương thức không hỗ trợ trường đó.

Không gửi file vào channel chỉ vì đó là channel mặc định. Hãy lấy destination từ cấu hình đã xác thực và kiểm tra file có được phép chia sẻ với toàn bộ thành viên channel hay không.

## 8. Chọn loại nội dung và metadata file

Trước khi upload, xác định filename, MIME type, kích thước, title và phần mô tả. Những giá trị này giúp người nhận hiểu file là gì và giúp hệ thống lưu trữ quản lý đúng.

| Loại file | Ví dụ | Lưu ý |
|---|---|---|
| PDF | Báo cáo sự cố, biên bản | Dễ xem và tải xuống; kiểm tra dữ liệu nhạy cảm trước khi chia sẻ |
| CSV | Danh sách sự kiện, số liệu | Tránh đưa thông tin cá nhân không cần thiết; kiểm tra dấu phân cách và encoding |
| PNG/JPEG | Ảnh biểu đồ, ảnh chụp màn hình | Dùng image block nếu chỉ cần preview; upload nếu cần file gốc |
| ZIP | Log bundle hoặc bộ tài liệu | Kiểm tra nội dung, giới hạn kích thước và loại bỏ secret trước khi đóng gói |
| TXT/JSON | Log đã lọc, dữ liệu debug | Không upload raw log nếu có token, cookie hoặc thông tin cá nhân |

Tên file nên có ý nghĩa, tránh ký tự gây nhầm lẫn và không chứa dữ liệu cá nhân. Có thể tạo filename từ loại báo cáo và mã sự kiện, ví dụ incident-INC-4821-summary.pdf. Đừng dùng tên file làm nơi chứa token, email hoặc thông tin bí mật.

Trước khi upload:

- Xác nhận file thuộc loại được phép.
- Kiểm tra kích thước theo giới hạn Slack và chính sách workspace hiện hành.
- Kiểm tra MIME type và phần mở rộng có phù hợp với nội dung thực tế.
- Loại bỏ credential, cookie, access token, dữ liệu cá nhân không cần thiết và thông tin bí mật trong log.
- Tính checksum nếu hệ thống cần xác minh file không bị thay đổi trong quá trình xử lý.
- Giới hạn thời gian lưu ở hệ thống nguồn nếu file chỉ là artefact tạm thời.

Không giả định mọi workspace có cùng giới hạn file hoặc retention. Hãy xử lý lỗi upload theo response thực tế và cấu hình workspace.

## 9. Kiểm soát dữ liệu nhạy cảm và quyền riêng tư

Slack channel là nơi có nhiều thành viên, ứng dụng tích hợp và chính sách retention khác nhau. Trước khi gửi file, hãy xác định ai có thể xem nội dung sau khi chia sẻ. Một file được gửi vào channel có thể được mọi thành viên có quyền trong channel truy cập; không dùng channel công khai cho dữ liệu chỉ dành cho một cá nhân hoặc nhóm nhỏ.

Các nguyên tắc cần tuân thủ:

- Chỉ upload dữ liệu cần thiết để người nhận xử lý công việc.
- Ẩn hoặc loại bỏ token, mật khẩu, cookie, khóa API và dữ liệu xác thực.
- Giảm thiểu thông tin cá nhân; che hoặc tổng hợp khi có thể.
- Kiểm tra channel ID và workspace trước khi chia sẻ.
- Không bật permalink công khai hoặc public sharing theo mặc định.
- Không ghi upload URL, bearer token, url_private hoặc nội dung file nhạy cảm vào log.
- Áp dụng retention và xóa file theo chính sách dữ liệu của tổ chức nếu có yêu cầu.
- Xử lý file tạm trên server an toàn, giới hạn quyền truy cập và xóa sau khi upload hoàn tất.

Với ảnh chụp màn hình, kiểm tra cả phần nền, tab trình duyệt, tên người dùng, email, URL nội bộ và thông báo có thể xuất hiện ngoài vùng nội dung chính. Với log bundle, lọc secret và dữ liệu nhạy cảm trước khi nén.

## 10. Xử lý lỗi upload và chia sẻ

Quy trình ba bước có thể thất bại ở từng giai đoạn. Cần lưu trạng thái rõ ràng để có thể tiếp tục hoặc xử lý lại đúng bước.

| Giai đoạn | Lỗi có thể gặp | Hành động |
|---|---|---|
| files.getUploadURLExternal | Token thiếu scope, app không được cài đúng, request thiếu filename/length | Kiểm tra installation, files:write và metadata request |
| POST bytes | Mạng lỗi, timeout, upload URL hết hạn hoặc body không đúng | Lấy upload URL mới nếu cần và truyền lại bytes; không complete khi upload chưa thành công |
| files.completeUploadExternal | File ID không hợp lệ, upload chưa hoàn tất, channel không có quyền truy cập | Kiểm tra file ID, trạng thái upload và channel membership |
| Chia sẻ thành công nhưng message thông báo lỗi | Slack đã có file nhưng message riêng không gửi được | Giữ file reference và retry riêng message nếu phù hợp |
| Timeout sau complete | Không chắc file đã được hoàn tất/chia sẻ chưa | Đối soát file metadata hoặc trạng thái upload trước khi tạo file mới |

Không retry mù toàn bộ quy trình nếu chỉ một bước thất bại. Ví dụ, nếu upload bytes thành công nhưng request complete bị timeout, việc lấy upload URL mới và upload lại có thể tạo file trùng. Hãy lưu file ID, trạng thái từng bước và thông tin request nội bộ để đối soát.

Dùng retry có giới hạn với backoff và jitter cho lỗi mạng tạm thời. Nếu Slack trả HTTP 429, tôn trọng Retry-After khi response cung cấp. Lỗi thiếu scope, channel không tồn tại hoặc file không hợp lệ cần sửa nguyên nhân trước khi thử lại.

## 11. Kiểm thử liên kết, image block và file upload

Tách formatter, URL resolver, file uploader và Slack API client để kiểm thử riêng. Dùng mock HTTP server cho các request upload và mock Slack SDK cho response API.

### Kiểm thử liên kết báo cáo

- URL được tạo từ hostname và route đã cấu hình.
- Chỉ dùng HTTPS trong môi trường production.
- Link không chứa access token hoặc dữ liệu nhạy cảm.
- Người nhận không có quyền sẽ bị hệ thống nguồn từ chối.
- unfurl_links và unfurl_media được thiết lập đúng theo loại dữ liệu.

### Kiểm thử image block

- image_url là HTTPS URL mà Slack có thể truy cập.
- alt_text mô tả đúng hình ảnh.
- URL không đến từ input tùy ý hoặc hostname không được phép.
- Ảnh private không bị phát hành thành URL công khai ngoài ý muốn.
- Payload Block Kit hợp lệ và có fallback text ở cấp message khi cần.

### Kiểm thử upload file

- files.getUploadURLExternal nhận đúng filename và length theo byte.
- Backend lấy đúng file ID và upload URL từ response.
- Upload request gửi raw bytes, không gửi JSON wrapper.
- Chỉ gọi files.completeUploadExternal sau khi upload bytes thành công.
- File được chia sẻ tới channel ID đúng.
- Permalink được lấy từ response, không tự dựng.
- Lỗi ở mỗi bước được lưu trạng thái và không tạo file trùng khi retry.
- Log không chứa upload URL, token hoặc nội dung nhạy cảm.

Dùng workspace và channel thử nghiệm để kiểm thử chia sẻ thật. Không upload file kiểm thử vào channel production vì file có thể tồn tại theo chính sách retention của workspace ngay cả khi message thông báo sau đó bị xóa.

## 12. Theo dõi và vận hành

Ghi log có cấu trúc với mã sự kiện nội bộ, workspace ID, channel ID, loại nội dung, file ID nếu được phép, trạng thái từng bước và thời gian xử lý. Không ghi access token, refresh token, webhook URL, upload URL hoặc url_private.

Các chỉ số nên theo dõi:

- Số link báo cáo được gửi và lỗi truy cập được báo về.
- Số image block bị Slack từ chối hoặc không tải được.
- Số file upload bắt đầu, hoàn tất, thất bại và cần đối soát.
- Độ trễ upload theo kích thước file.
- Số lỗi theo giai đoạn API và mã lỗi Slack.
- Số file được chia sẻ tới từng destination.
- Số lần retry và file trùng được phát hiện.

Nếu file là artefact tạm thời, có thể lưu liên kết giữa file ID Slack và bản ghi nghiệp vụ để quản lý vòng đời. Không xóa file chỉ vì message liên kết bị xóa nếu người nhận vẫn cần file đó; ngược lại, cũng không giữ file vô thời hạn nếu chính sách yêu cầu dọn dẹp.

## 13. Ví dụ quyết định cho ba tình huống

### Tình huống A: Báo cáo KPI cập nhật liên tục

Dashboard thay đổi mỗi vài phút và người nhận cần xem dữ liệu mới nhất. Gửi link tới dashboard có xác thực, kèm thời điểm tạo thông báo. Không upload PDF lặp lại sau mỗi lần refresh vì người nhận có thể mở dashboard để xem phiên bản mới.

### Tình huống B: Biểu đồ cảnh báo cần xem ngay

Một biểu đồ độ trễ tăng đột biến giúp người trực nhận ra xu hướng. Dùng image block với URL ảnh mà Slack truy cập được và alt_text mô tả điều bất thường. Kèm link tới dashboard chi tiết để người trực lọc theo service và thời gian.

### Tình huống C: Báo cáo sự cố cần lưu và chuyển giao

Nhóm vận hành cần một bản PDF hoặc CSV để đính kèm hồ sơ sự cố. Upload file bằng external upload flow, chia sẻ vào channel đã được phê duyệt và gửi message chứa mô tả cùng permalink. Lưu file ID và mã incident để có thể đối soát sau này.

## 14. Checklist trước khi chia sẻ nội dung

- [ ] Đã chọn link, image block hay file theo mục đích người nhận.
- [ ] Link báo cáo dùng HTTPS, có xác thực và không chứa secret.
- [ ] Preview/unfurl được kiểm soát theo độ nhạy cảm của dữ liệu.
- [ ] Image block có image_url mà Slack truy cập được và alt_text hữu ích.
- [ ] Ảnh private không bị phát hành qua URL công khai ngoài ý muốn.
- [ ] File được upload bằng files.getUploadURLExternal, truyền bytes và files.completeUploadExternal.
- [ ] Bot token có files:write và quyền truy cập channel đích.
- [ ] File ID và permalink được lấy từ response Slack.
- [ ] Không dùng URL riêng tư như thể là URL công khai.
- [ ] Filename, MIME type, kích thước và nội dung file được kiểm tra.
- [ ] Đã lọc credential và dữ liệu cá nhân trước khi chia sẻ.
- [ ] Có retry theo từng giai đoạn và cơ chế đối soát timeout.
- [ ] Đã kiểm thử trong workspace/channel thử nghiệm.
- [ ] Log không chứa token, upload URL hoặc dữ liệu nhạy cảm.

Liên kết báo cáo phù hợp khi nội dung cần được quản lý trong ứng dụng nguồn; image block phù hợp khi cần xem hình ngay trong message; file upload phù hợp khi người nhận cần một tài liệu lưu trong Slack. Khi kiểm tra quyền ở cả hệ thống nguồn và workspace, dùng API upload hiện hành, bảo vệ URL và xử lý từng giai đoạn riêng, ứng dụng Java/Spring có thể chia sẻ đúng nội dung cho đúng người nhận mà không làm lộ dữ liệu hoặc tạo file trùng.
